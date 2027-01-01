"""Atlas Neural Live (v0.59.0) : la carte de tout ce qui existe et travaille vraiment dans Atlas, mesuré au moment où quelqu'un regarde.

Un nœud = un élément réel et identifié. Un lien = une relation réelle : lancé par, hébergé par, calcule sur, occupe la mémoire de, connecté à, suivi de.
Une mesure que le PC, Ollama ou llama.cpp ne donne pas vaut None ; l'écran l'écrit. Rien n'est lu quand aucune vue n'est ouverte.
Les titres des notes et le texte des discussions ne sortent jamais d'ici.
"""
import contextlib
import hashlib
import json
import math
import os
import re
import sqlite3
import threading
import time
from pathlib import Path
from urllib.parse import quote

from . import branches, paquets, systeme, themes
from .paquets import BUS, KEEP

REGIONS = {"coeur": "Cœur d'Atlas", "orch": "Orchestration", "skills": "Skills et agents", "calcul": "Calcul CPU et GPU", "ia": "Modèles et experts", "appr": "Apprentissage", "routes": "Routes d'Atlas", "mem": "Mémoire", "lex": "Lexique", "res": "Réseau", "stock": "Stockage", "pcs": "Autres PC"}
STATES = {"a": "Actif", "v": "En veille", "h": "Hors ligne"}
LINKS = ("contient", "lancé par", "calcule sur", "occupe la mémoire de", "connecté à", "suivi de", "s'appuie sur", "rangé dans", "hébergé par", "a appris de", "échange avec", "va avec", "raccourcit")
EXCHANGE = 10                # processeur, mémoires et cartes : les données y passent dans les deux sens
MIN = 0.9                      # deux vues ouvertes partagent la même mesure
WATCHED = 30                   # secondes après la dernière lecture
MAX_NOTES, MAX_EXPERTS = 240, 1200
QUIET = 64 << 10             # octets par seconde en dessous desquels un programme est au repos
# Budgets de détails, pas des limites sur les données stockées.
DENSITY = {"low": (120, 300), "medium": (240, 1500), "high": (750, 2200), "max": (1500, 3000), "auto": (240, 1500)}
# Skills et agents montrés un par un, puis dans un thème ouvert. En dessous de la première limite, ils le sont tous, sans thème.
CARDS = {"low": (150, 400), "medium": (600, 1000), "high": (900, 1500), "max": (1200, 2000), "auto": (600, 1000)}
WORDS = {"low": 80, "medium": 200, "high": 320, "max": 500, "auto": 200}       # mots du lexique dessinés
TRAIL = 600                 # secondes pendant lesquelles les éléments d'une réponse restent dessinés
YOUNG = 86400               # un neurone est « nouveau » pendant 24 heures
TRIES, ALL_TRIES = 24, 3000     # essais non retenus ou remplacés, montrés en retrait : les derniers, ou tous en « Maximale »
FAMILIES = 40               # familles d'architectures et fiches à variantes dessinées, au plus
HIDDEN = re.compile(r"^(sqlite_|pieces_fts|local_index_meta)")
UNKNOWN = "non mesurable"

# Services d'Atlas : (id, région, nom, rôle, attribut de State, services sur lesquels il s'appuie d'après server.State).
SERVICES = [
    ("s:interface", "orch", "Interface", "Reçoit tes clics et tes messages, renvoie les réponses à l'écran", None, ("s:moteur", "s:memoire")),
    ("s:moteur", "orch", "Moteur de réponses", "Choisit l'IA, lui envoie la question et lit sa réponse", "engine", ()),
    ("s:agent", "orch", "Agents", "Mène les travaux confiés, étape par étape", "agent", ("s:moteur", "s:memoire", "s:connecteurs")),
    ("s:skills", "skills", "Skills et agents", "Bibliothèque des savoir-faire", "skills", ("s:moteur",)),
    ("s:taches", "orch", "Tâches programmées", "Lance un travail à l'heure prévue", None, ("s:agent",)),
    ("s:studio", "orch", "Studio autonome", "Écrit et teste des projets", "studio", ("s:moteur", "s:memoire")),
    ("s:activite", "orch", "Activité en direct", "Journal de ce que fait Atlas", None, ()),
    ("s:telechargement", "orch", "Téléchargements", "Installe les IA", None, ("s:moteur",)),
    ("s:memoire", "mem", "Mémoire", "Écrit et retrouve discussions, notes et souvenirs", None, ()),
    ("s:index", "mem", "Index de la mémoire", "Retrouve les textes par les mots et par le sens", "sense", ("s:memoire", "s:moteur")),
    ("s:relecture", "mem", "Relecture", "Ton IA relit les fiches et la mémoire", "reviewer", ("s:memoire", "s:skills", "s:moteur")),
    ("s:disques", "appr", "Apprendre le PC", "Lit les documents des disques que tu as choisis", "pc_learner", ("s:memoire",)),
    ("s:apprentissage", "appr", "Apprentissage web", "Lit des sources autorisées", "learner", ("s:memoire", "s:web")),
    ("s:explorateur", "appr", "Explorateur web", "Explore une question sur le web", "explorer", ("s:memoire", "s:moteur", "s:web")),
    ("s:sites", "appr", "Apprendre un site", "Lit un site entier", "sites", ("s:memoire", "s:moteur", "s:web")),
    ("s:veille", "appr", "Lecture approfondie", "Suit tes sujets", "topics", ("s:memoire", "s:moteur", "s:web")),
    ("s:professeur", "appr", "Mode Professeur", "Écrit des leçons", "teacher", ("s:memoire", "s:moteur", "s:examen")),
    ("s:savoir", "mem", "Savoir technique", "Fiches intégrées et bibliothèques techniques réellement consultées", None, ("s:moteur",)),
    ("s:examen", "appr", "Examen", "Mesure les progrès", "exam", ("s:memoire", "s:moteur", "s:evolution")),
    ("s:erreurs", "appr", "Erreurs corrigées", "Refait les exercices tirés de tes corrections", "mistakes", ("s:memoire", "s:moteur")),
    ("s:labo", "appr", "Labo sécurité", "S'entraîne sur des cas de sécurité", "lab", ("s:memoire", "s:moteur")),
    ("s:neurolab", "appr", "Labo de réseaux", "Entraîne de petits réseaux", "neurolab", ()),
    ("s:evolution", "appr", "Entraînement du cerveau", "Entraîne une version spécialisée du modèle", "evolution", ("s:memoire", "s:moteur")),
    ("s:evolver", "appr", "Amélioration des skills", "Améliore les savoir-faire", "evolver", ("s:skills", "s:moteur")),
    ("s:reflexes", "appr", "Réflexes", "Petits réseaux qui apprennent de tes choix", None, ()),
    ("s:conscience", "coeur", "Conscience", "Atlas lit ses propres travaux, prévient et se répare", None, ("s:activite", "s:reflexes")),
    ("s:evolutive", "appr", "Intelligence évolutive", "ACEE, DNGE et ANRE, surveillés par Guardian", None, ()),
    ("s:web", "res", "Lecture du web", "Télécharge les pages publiques", None, ()),
    ("s:enligne", "res", "IA en ligne", "Appelle les IA en ligne que tu as activées", None, ()),
    ("s:connecteurs", "res", "Connecteurs", "Relie Atlas à d'autres services", None, ()),
    ("s:telephone", "res", "Mon téléphone", "Ouvre Atlas à tes téléphones reliés", None, ("s:interface",)),
    ("s:parc", "res", "Mini-datacenter", "Partage le calcul entre tes appareils", None, ()),
    ("s:reseau", "res", "PC experts", "Interroge les autres Atlas reliés", None, ()),
]
PROGRAMS = {"ollama.exe": "Moteur Ollama", "ollama": "Moteur Ollama", "llama-server.exe": "Calcul de l'IA", "llama-server": "Calcul de l'IA", "atlas-ia.exe": "Fenêtre d'Atlas", "conhost.exe": "Console Windows",
            "msedgewebview2.exe": "Affichage de la fenêtre", "node.exe": "Programme d'un connecteur", "tailscale.exe": "Lien Tailscale"}
WEBVIEW = {"gpu-process": "Affichage : carte graphique", "renderer": "Affichage : la page", "utility": "Affichage : service", "crashpad-handler": "Affichage : surveillance des pannes"}


def size(n):
    if n is None:
        return UNKNOWN
    for unit in ("o", "Ko", "Mo", "Go"):
        if n < 1024 or unit == "Go":
            return (f"{n:.0f}" if unit == "o" or n >= 100 else f"{n:.1f}").replace(".", ",") + " " + unit
        n /= 1024


def pct(v):
    return UNKNOWN if v is None else (f"{v * 100:.1f}" if v < .1 else f"{v * 100:.0f}").replace(".", ",") + " %"


def scale(value, full):
    """Échelle logarithmique pour un débit ou une taille : 0 si rien, 1 au maximum. La valeur exacte reste dans la fiche."""
    return 0.0 if not value or value <= 0 else min(1.0, math.log1p(value / 1024) / math.log1p(max(full, 2048) / 1024))


def short(name):
    return str(name).split("/")[-1]


def veiled(ip):
    """Adresse abrégée : assez pour reconnaître un service, pas pour la recopier depuis une capture d'écran."""
    parts = str(ip).split(".")
    return ".".join(parts[:2]) + ".×.×" if len(parts) == 4 else ":".join(str(ip).split(":")[:2]) + ":…"


class Sketch:
    """Les nœuds et les liens d'une mesure."""

    def __init__(self):
        self.nodes, self.index, self.links = [], {}, {}

    def node(self, ident, region, kind, name, parent=None, level=1, a=None, s=None, w=.3, facts=(), bars=(), link=0, born=0, neurons=0, fresh=0, history=()):
        """``born`` : date de création, pour ce qu'Atlas a créé. ``neurons`` : neurones de l'élément, dont ``fresh`` nés récemment."""
        if ident in self.index:
            return
        self.index[ident] = len(self.nodes)
        self.nodes.append({"id": ident, "r": region, "k": kind, "n": str(name)[:80], "p": parent, "z": level, "a": a, "s": s or ("a" if a is not None and a > .004 else "v"), "w": min(1.0, max(0.0, w or 0.0)), "f": facts, "b": bars, "new": (round(born), neurons, fresh), "history": history})
        if parent:
            self.link(parent, ident, link)

    def link(self, a, b, kind, weight=None):
        if a != b:
            self.links[a, b, kind] = weight


class Live:
    def __init__(self, state):
        self.state, self.lock = state, threading.Lock()
        self.root, self.closed = os.getpid(), False
        self.at, self.last, self.version, self.signature = None, None, 0, None
        self.processes, self.cores, self.commands, self.slow, self.busy = systeme.Processes(), None, {}, {}, set()
        self.asking, self.homes = {}, {}
        self.open, self.threads, self.io, self.net, self.cost, self.linked = {}, {}, None, None, 0.0, {}
        self.density = "auto"
        self.trace, self.grains, self.halo, self.pale = set(), {}, {}, set()
        self.moved, self.looked = {}, None              # débit de chaque programme ; dernière lecture par un écran
        self.stored = 0                                 # éléments de la mémoire, comptés en qualité maximale
        self.empty = {}                                 # autres PC sans 3D : {point: pourquoi}
        self.failed = {}                                # lectures qui viennent d'échouer : {nom: erreur}
        self.births, self.known = {}, None              # réseaux créés par Atlas : le résumé, et ceux déjà vus

    # ------------------------------------------------------------------ lectures lentes, hors de l'affichage
    def every(self, key, seconds, read, default=None, keep=False):
        """Dernière valeur connue ; relue en arrière-plan quand elle a vieilli."""
        at, value = self.slow.get(key, (None, default))
        if (at is None or time.monotonic() - at > seconds) and key not in self.busy and not self.closed:
            self.busy.add(key)

            def work():
                try:
                    with BUS.silent():
                        self.slow[key] = (time.monotonic(), read())
                    self.failed.pop(key, None)
                except Exception as exc:              # moteur arrêté : l'ancienne valeur ne vaut plus rien, sauf ce qui dure (``keep``)
                    self.failed[key] = exc
                    self.slow[key] = (time.monotonic(), value if keep and at is not None else default)
                finally:
                    self.busy.discard(key)
            threading.Thread(target=work, daemon=True, name="neural-live").start()
        return value

    def close(self):
        """Laisse finir la lecture en cours : la base de données ne doit plus être ouverte quand Atlas se ferme."""
        self.closed, end = True, time.monotonic() + 3
        while self.busy and time.monotonic() < end:
            time.sleep(.02)

    def _command(self, pid, created):
        key = (pid, created)
        if key not in self.commands:
            try:
                self.commands[key] = systeme.psutil.Process(pid).cmdline()
            except Exception:
                self.commands[key] = []
        return self.commands[key]

    def _models(self):
        """IA installées et chargées, avec ce que le moteur en dit : couches, experts, place."""
        from ..ollama import request
        engine, out = self.state.engine, {"installed": [], "loaded": {}, "info": {}, "ready": False}
        old = (self.slow.get("models") or (0, None))[1] or {}
        if engine.ready():
            out["ready"] = True
            with request("/api/tags", timeout=3) as r:
                out["installed"] = [{"name": m["name"], "size": m.get("size") or 0, "digest": m.get("digest", ""), **{k: (m.get("details") or {}).get(k) for k in ("parameter_size", "quantization_level", "family")}} for m in json.load(r).get("models", [])]
            with request("/api/ps", timeout=3) as r:
                for m in json.load(r).get("models", []):
                    out["loaded"][m["name"]] = {"engine": "ollama", "size": m.get("size") or 0, "vram": m.get("size_vram") or 0, "ctx": m.get("context_length")}
        for m in out["installed"]:
            info = (old.get("info") or {}).get(m["digest"])
            if info is None:
                with request("/api/show", {"model": m["name"]}, timeout=5) as r:
                    shown = json.load(r)
                info = self._sizes(shown.get("model_info") or {})
                found = re.search(r"(?m)^FROM (.+)$", str(shown.get("modelfile") or ""))
                info["file"] = found[1].strip() if found else ""
            out["info"][m["digest"]] = info
            out["info"][m["name"]] = info
        llama = engine.llama
        if llama is not None:
            for m in llama.items(shared=False):
                out["installed"].append({"name": m["name"], "size": m.get("size") or 0, "digest": m["name"]})
            if llama.alive() and llama.name:
                from ..gguf_file import header
                info = (old.get("info") or {}).get(llama.name)
                if not info:
                    path = llama.paths(llama.name)
                    info = {}
                    if path:                                  # une IA répartie n'est pas dans un seul fichier de ce PC
                        with open(path[0], "rb") as f:
                            info = {**self._sizes(header(f)[0]), "file": str(path[0])}
                out["info"][llama.name] = info
                out["loaded"][llama.name] = {"engine": "llama", "size": 0, "vram": None, "ctx": None}
        return out

    @staticmethod
    def _sizes(info):
        arch = info.get("general.architecture", "")
        return {"arch": arch, **{k: info.get(f"{arch}.{v}") for k, v in (("layers", "block_count"), ("experts", "expert_count"), ("used", "expert_used_count"), ("width", "embedding_length"), ("heads", "attention.head_count"))}}

    def _base(self):
        """Tables de la base de connaissances et dernières notes : des nombres et des types, jamais un titre ni un texte."""
        rows, wide = {}, self._opened("table:notes")
        density = self.density
        base, expanded = DENSITY[density]
        limit = expanded if wide else base
        # Messages : uniquement des identifiants, jamais le contenu ni le titre.
        message_limit = min(1000, limit) if self._opened("table:messages") else 0
        with contextlib.closing(sqlite3.connect(f"file:{quote(Path(self.state.memory.db).as_posix())}?mode=ro", uri=True, timeout=5)) as c:
            for (name,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall():
                if not HIDDEN.match(name):
                    rows[name] = c.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0]
            notes = c.execute("SELECT id,kind,length(text),updated,off FROM notes ORDER BY updated DESC LIMIT ?", (limit,)).fetchall()
            have, extra = {n[0] for n in notes}, sorted(int(i[5:]) for i in self.trace if i.startswith("note:") and i[5:].isdigit())
            extra = [i for i in extra if i not in have]       # données à l'IA pour la dernière réponse : toujours dessinées
            if extra:
                notes += c.execute(f"SELECT id,kind,length(text),updated,off FROM notes WHERE id IN ({','.join('?' * len(extra))})", extra).fetchall()
            kinds = c.execute("SELECT kind, COUNT(*) FROM notes GROUP BY kind ORDER BY kind").fetchall()
            excluded = [n for n in self.state.evolutive.config.get("excluded_chats", []) if isinstance(n, int)]
            where = " WHERE chat NOT IN (" + ",".join("?" for _ in excluded) + ")" if excluded else ""
            messages = c.execute("SELECT id, chat, role FROM messages" + where + " ORDER BY id DESC LIMIT ?", (*excluded, message_limit)).fetchall()
        cognitive = None
        if self._opened("cog:memory"):
            store = self.state.evolutive.store
            facts = store.rows("SELECT f.id, f.confidence, f.validations, f.refutations, f.status, s.id AS sid, o.id AS oid FROM facts f LEFT JOIN concepts s ON s.name=f.subject LEFT JOIN concepts o ON o.name=f.object ORDER BY f.updated DESC LIMIT ?", (min(limit, 750),))
            cognitive = {"facts": facts, "count": store.one("SELECT COUNT(*) n FROM facts")["n"]}
        sense = self.state.sense
        done = branches.indexed(sense, [n[0] for n in notes]) if sense.on else None
        # v0.84.0 : en qualité maximale, tout ce qui n'a pas son propre élément a quand même son point.
        rest, facts = {}, 0
        if density == "max":
            with branches.opened(self.state.memory.db) as c:
                rest = branches.beyond(sense, c.execute("SELECT id,kind,updated,off FROM notes"), {n[0] for n in notes})
            facts = self.state.evolutive.store.one("SELECT COUNT(*) n FROM facts")["n"]
        return {"rest": rest, "facts": facts, "tables": rows, "index": done, "notes": notes, "kinds": kinds, "messages": messages, "density": density, "cognitive": cognitive}

    def _evolutive(self):
        """État des moteurs. Base occupée : ce qu'Atlas sait sans elle, plutôt que rien."""
        e = self.state.evolutive
        try:
            return e.status()
        except sqlite3.Error:
            return {"active": e.config["active"], "mode": e.mode, "config": e.config}

    def _why(self):
        """En mots simples, pourquoi les réseaux ne viennent pas d'être lus ; vide si tout va bien."""
        exc = self.failed.get("networks")
        if exc is None:
            return "" if "networks" in self.slow else "Atlas lit ses réseaux…"
        busy = isinstance(exc, sqlite3.OperationalError) and ("locked" in str(exc) or "busy" in str(exc))
        return "La base des réseaux est occupée par un autre travail d'Atlas. Il réessaie tout seul." if busy else f"La base des réseaux n'a pas pu être lue ({type(exc).__name__}). Atlas réessaie tout seul."

    def _networks(self):
        from ..evolutive.adl import links
        from ..evolutive.dnge import neurons, newborn
        from ..evolutive import expertise
        from ..progres import machine, title
        store = self.state.evolutive.store
        fields, since = "id,name,domain,version,params,state,origin,created,parent,spec,metrics", time.time() - YOUNG
        # Tous ceux en service, même anciens : les essais non retenus, plus nombreux, ne doivent pas les pousser dehors.
        nets = store.rows(f"SELECT {fields} FROM networks WHERE state='actif' ORDER BY id DESC") + store.rows(f"SELECT {fields} FROM networks WHERE state!='actif' ORDER BY id DESC LIMIT {ALL_TRIES if self.density == 'max' else TRIES}")
        tasks = store.rows("SELECT id,kind,state,updated,payload FROM tasks WHERE state IN ('running','queued') ORDER BY id LIMIT 30")
        try:
            usage = expertise.stats(store)
        except (ValueError, KeyError, TypeError, AttributeError):       # un seul score abîmé ne doit pas cacher tous les réseaux
            usage = {}
        activations = {}
        for a in store.rows("SELECT * FROM expert_layer_samples WHERE network IN (SELECT id FROM networks WHERE state='actif')"):
            activations.setdefault(a["network"],{})[a["layer"]] = a
        # Historique des versions gardées, jamais les candidats non validés.
        hist = {}
        for v in store.rows("SELECT id,domain,created,metrics,params FROM networks WHERE state IN ('actif','archivé','éteint') ORDER BY id DESC"):
            rows = hist.setdefault(v["domain"],[])
            if len(rows) >= 30:
                continue
            try:
                score = json.loads(v["metrics"] or "{}").get("test_scellé")
            except (ValueError, TypeError, AttributeError):
                continue
            if isinstance(score,(float,int)) and 0 <= score <= 1:
                rows.append({"id":v["id"],"ts":v["created"],"score":score,"params":v["params"]})
        out = []
        for n in nets:
            n = dict(n)
            n["nouveaux"], n["liens"] = {}, []
            try:
                layers = json.loads(n["spec"])["couches"]
                n["neurones"] = neurons(layers)
                n["nouveaux"] = newborn(store, n, since) if n["state"] == "actif" else {}
                n["liens"] = [{"domaine": x.get("domaine"), "titre": title(store, str(x.get("domaine")))} for x in links(layers)]
                n["layers"] = [{**({"liaison": title(store, str(joined[0].get("domaine")))} if (joined := links([x])) else {}), **{k: v for k, v in x.items() if isinstance(v, (str, int, float))}, "neurones": neurons([x])} for x in layers]
            except (ValueError, KeyError, TypeError, AttributeError):
                n["layers"], n["neurones"] = [], None
            n.pop("spec")
            try:
                n["metrics"] = json.loads(n["metrics"] or "{}")
            except (ValueError, TypeError):
                n["metrics"] = {}
            n["metrics"] = n["metrics"] if isinstance(n["metrics"], dict) else {}
            try:
                n["titre"], n["machine"] = title(store, n["domain"]), machine(n)
            except (ValueError, KeyError, TypeError, AttributeError):       # matière d'une autre version d'Atlas
                n["titre"], n["machine"] = str(n["domain"]), "ce PC"
            n["usage"] = usage.get(n["id"],{})
            n["activation"] = activations.get(n["id"],{})
            n["history"] = list(reversed([r for r in hist.get(n["domain"],[]) if r["id"]<=n["id"]]))
            out.append(n)
        chat = store.get_meta("demandes_bilan", {}) or {}
        attempts = store.rows("SELECT domain,difficulty,split,COUNT(*) n,SUM(correct) ok FROM attempts WHERE route='symbolique' GROUP BY domain,difficulty,split")
        competences = store.rows("SELECT domain,state,level FROM competences")
        research = store.rows("SELECT verdict,cost FROM experiments WHERE engine='anre'")
        total_s = sum(json.loads(r["cost"] or "{}").get("durée_s",0) or 0 for r in research)
        from ..evolutive import familles
        groups = [{**f, "titre": title(store, f["tâche"])} for f in familles.of_store(store)]
        return {"familles": groups, "chat": chat.get("id") if chat.get("utilisé") else None, "served": store.get_meta("demandes_servi", 0), "nets": out, "tasks": tasks, "current_task":store.get_meta("worker_current_task"),
                "attempts":attempts, "competences":competences, "anre":{"essais":len(research),"confirmés":sum(r["verdict"]=="amélioration confirmée" for r in research),"durée_s":total_s},
                "invented":len(store.get_meta("exercices_inventés",[]) or []),
                "machine_runs":store.one("SELECT COUNT(*) n FROM machine_runs")["n"]}

    def _files(self):
        out = []
        for p in sorted(Path(self.state.path).iterdir()):
            if p.is_file() and p.suffix in (".sqlite3", ".log"):
                out.append((p.name, p.stat().st_size, str(p)))
        p = Path(self.state.path) / "evolutive" / "evolutive.sqlite3"
        return out + ([("evolutive.sqlite3", p.stat().st_size, str(p))] if p.is_file() else [])

    def _links(self):
        return systeme.connections({p["pid"] for p in self.family})

    def _opened(self, ident, seconds=WATCHED):
        return time.monotonic() - self.open.get(ident, -99) < seconds

    # ------------------------------------------------------------------ une mesure
    def _rate(self, ident):
        """Activité d'un service : ses échanges réellement vus dans les trois dernières secondes, 1 à partir de huit."""
        return min(1.0, BUS.recent(ident)[0] / 8)

    def _calcul(self, m, load):
        cpu = load["cpu"]
        used, self.cores = systeme.cores(self.cores)
        m.node("cpu", "calcul", "Processeur", "Processeur", None, 0, None if cpu["percent"] is None else cpu["percent"] / 100, w=1, facts=[("Cœurs logiques", cpu["threads"]), ("Occupation", pct(None if cpu["percent"] is None else cpu["percent"] / 100))],
               bars=[("CPU", cpu["percent"])])
        for i, v in enumerate(used):
            m.node(f"coeur:{i}", "calcul", "Cœur CPU", f"Cœur {i}", "cpu", 1, v, w=.55, facts=[("Occupation", pct(v))], bars=[("CPU", None if v is None else 100 * v)])
            m.link("cpu", f"coeur:{i}", 0, v)
        detail = self.state.load.detail()
        engines, held, cards = {}, {}, {}
        if detail:
            engines, held = systeme.engines(detail[1]), systeme.held(detail[2])
            cards = {tuple(c["luid"]): c["name"] for c in detail[0]}
        names = {}
        for i, g in enumerate(load["gpus"]):
            luid = next((k for k, n in cards.items() if n == g["name"] and k not in names), None)
            gid = f"gpu:{i}"
            if luid:
                names[luid] = i
            a = None if g["percent"] is None else g["percent"] / 100
            m.node(gid, "calcul", "Carte graphique", g["name"], None, 0, a, w=1, facts=[("Occupation", pct(a)), ("Mémoire vidéo", f"{g['vram_used'] if g['vram_used'] is not None else '?'} sur {g['vram_total']} Go")], bars=[("GPU", g["percent"]), ("VRAM", g["vram_percent"])])
            v = None if g["vram_percent"] is None else g["vram_percent"] / 100
            m.node(f"vram:{i}", "mem", "Mémoire vidéo", "VRAM · " + g["name"], None, 0, v, w=min(1, .4 + g["vram_total"] / 32), facts=[("Utilisée", f"{g['vram_used'] if g['vram_used'] is not None else '?'} sur {g['vram_total']} Go")], bars=[("VRAM", g["vram_percent"])])
            # Ni Windows ni la carte ne donnent ces débits en octets : le poids d'un lien est l'occupation mesurée de celui qui calcule.
            m.link(gid, f"vram:{i}", EXCHANGE, a)
        same, copies = {}, {}
        for (luid, n), e in sorted(engines.items()):
            if luid in names:
                same[luid, e["type"]] = same.get((luid, e["type"]), 0) + 1
                v = min(1.0, e["load"] / 100)
                m.node(f"moteur:{names[luid]}:{n}", "calcul", "Moteur de la carte graphique", f"{e['type']} (n° {n})", f"gpu:{names[luid]}", 1, v, w=.35, facts=[("Occupation", pct(v)), ("Programmes qui s'en servent", len(e["pids"]))], bars=[("GPU", 100 * v)])
                m.link(f"gpu:{names[luid]}", f"moteur:{names[luid]}:{n}", 0, v)
                if "copy" in e["type"].lower():            # le moteur qui déplace les données entre la mémoire vive et la carte
                    copies[names[luid]] = max(copies.get(names[luid], 0.0), v)
        for i in range(len(load["gpus"])):
            m.link("cpu", f"gpu:{i}", EXCHANGE, copies.get(i))
            m.nodes[m.index[f"gpu:{i}"]]["f"].append(("Copies avec la mémoire vive", pct(copies.get(i))))
        ram = load["ram"]
        m.node("ram", "mem", "Mémoire vive", "RAM", None, 0, ram["percent"] / 100, w=1, facts=[("Utilisée", f"{ram['used']} sur {ram['total']} Go")], bars=[("RAM", ram["percent"])])
        m.link("cpu", "ram", EXCHANGE, None if cpu["percent"] is None else cpu["percent"] / 100)
        return names, engines, held

    def _process(self, m, load, names, engines, held):
        root, mine, count = self.root, {t.native_id: t.name for t in threading.enumerate()}, load["cpu"]["threads"]
        self.family = self.processes.read(root)
        total, now, alive, self.ident = load["ram"]["total"] * 2 ** 30, time.monotonic(), {}, {}
        ollama = getattr(self.state.engine.child, "pid", None)
        llama = getattr(getattr(self.state.engine.llama, "proc", None), "pid", None)
        neural = getattr(self.state.engine.neural.proc, "pid", None)
        for p in self.family:
            low = p["name"].lower()
            self.ident[p["pid"]] = "serveur" if p["pid"] == root else "ollama" if p["pid"] == ollama else "llama" if p["pid"] == llama else "neuronal" if p["pid"] == neural else f"p:{p['pid']}"
        for p in self.family:
            pid, low, ident = p["pid"], p["name"].lower(), self.ident[p["pid"]]
            name = {"serveur": "Serveur d'Atlas", "llama": "Second moteur (llama.cpp)", "neuronal": "Cerveau neuronal"}.get(ident) or PROGRAMS.get(low) or p["name"]
            if low.startswith(("msedgewebview2", "python")) and ident.startswith("p:"):
                command = self._command(pid, p["created"])
                kind = next((x[7:] for x in command if x.startswith("--type=")), "")
                module = next((command[i + 1] for i, x in enumerate(command[:-1]) if x == "-m"), "")
                name = WEBVIEW.get(kind, name) if low.startswith("ms") else {"atlas.activity": "Fenêtre d'activité", "atlas.evolutive.worker": "Moteurs évolutifs", "atlas.evolutive.guardian": "Guardian"}.get(module, "Programme Python d'Atlas")
            a = None if p["cpu"] is None else min(1.0, p["cpu"] / count)
            gpu = sum(e["pids"].get(pid, 0) for e in engines.values()) if engines else None
            vram = sum(v for (card, who), v in held.items() if who == pid) if held else None
            m.node(ident, "orch", "Processus", name, None if p["parent"] is None else self.ident.get(p["parent"]), 0 if ident in ("serveur", "ollama", "llama", "neuronal") else 1, a, w=.35 + .65 * scale(p["ram"], total), link=1,
                   facts=[("Programme", p["name"]), ("Numéro (PID)", pid), ("Processeur", pct(a)), ("Mémoire vive", size(p["ram"])), ("Carte graphique", pct(None if gpu is None else min(1, gpu / 100))), ("Mémoire vidéo", size(vram) if vram is not None else UNKNOWN),
                          ("Lecture et écriture", UNKNOWN if p["io"] is None else size(p["io"]) + "/s"), ("Fils d'exécution", len(p["threads"]))],
                   bars=[("CPU", None if a is None else 100 * a), ("GPU", None if gpu is None else min(100, gpu)), ("RAM", 100 * p["ram"] / total), ("VRAM", None if vram is None or not load["gpus"] else min(100, 100 * vram / (load["gpus"][0]["vram_total"] * 2 ** 30 or 1)))])
            m.link(ident, "ram", 3, p["ram"] / total)
            m.link(ident, "cpu", 2, a)
            self.moved[ident] = p["io"]
            for (luid, n), e in engines.items():
                if luid in names and e["pids"].get(pid, 0) >= .5:
                    self.linked[ident, f"moteur:{names[luid]}:{n}"] = now          # gardé quelques secondes : un lien ne clignote pas
            for (luid, who), v in held.items():
                if who == pid and luid in names and v > 1 << 20:
                    m.link(ident, f"vram:{names[luid]}", 3, v / (load["gpus"][names[luid]]["vram_total"] * 2 ** 30 or 1))
            for t in p["threads"]:
                key = (pid, t["tid"])
                alive[key] = self.threads.get(key, now)
                if now - alive[key] < 2.5 and self.last:                          # un fil qui sert une seule requête ne reste pas assez longtemps pour être suivi
                    continue
                title = mine.get(t["tid"], "") if pid == root else ""
                m.node(f"t:{pid}:{t['tid']}", "orch", "Fil d'exécution (thread)", title or f"Fil {t['tid']}", ident, 2, t["cpu"], w=.12, facts=[("Numéro", t["tid"]), ("Processus", name), ("Part d'un cœur", pct(t["cpu"])), ("État", systeme.IDLE_WAIT.get(t["state"], "prêt"))],
                       bars=[("CPU", None if t["cpu"] is None else 100 * t["cpu"])])
        self.threads = alive
        self.linked = {k: at for k, at in self.linked.items() if now - at < 12}
        by = {i: pid for pid, i in self.ident.items()}
        for (ident, engine) in self.linked:
            if ident in m.index and engine in m.index:
                n = int(engine.rsplit(":", 1)[1])
                m.link(ident, engine, 2, min(1, sum(e["pids"].get(by.get(ident), 0) for (l, k), e in engines.items() if k == n and l in names) / 100))
        for known in [k for k in self.commands if k[0] not in by.values()]:
            del self.commands[known]

    def _services(self, m):
        from ..arret import running
        s, jobs = self.state, running(self.state)
        flags = {"s:studio": s.studio.active, "s:evolution": bool(s.evolution.running), "s:reflexes": bool(s.plus.reflexes.busy), "s:telechargement": bool(s.engine.download["active"]), "s:parc": "Mini-datacenter" in jobs, "s:moteur": s.engine.generation_lock.locked(),
                 "s:agent": s.agent.running, "s:conscience": bool(s.conscience.trying), "s:apprentissage": bool(s.learner.running)}
        evo = self.every("evo", 5, self._evolutive, {}) or {}
        off = {"s:conscience": not s.conscience.on, "s:telephone": not s.plus.phone.open, "s:parc": not s.parc.config["on"], "s:enligne": not s.online.config.get("enabled"), "s:evolutive": not evo.get("active"), "s:connecteurs": not s.connectors.active(), "s:reseau": not s.cluster.list()}
        flags["s:evolutive"] = bool(evo.get("worker_alive")) and bool((evo.get("queue") or {}).get("running")) and (evo.get("guardian") or {}).get("state") == "actif" and (evo.get("guardian") or {}).get("fresh")
        for ident, region, name, role, attr, needs in SERVICES:
            job = getattr(s, attr) if attr else None
            on = flags.get(ident, bool(getattr(job, "running", False)))
            n, moved = BUS.recent(ident, 30)
            a = 1.0 if on else self._rate(ident)
            message = getattr(job, "message", "") if on else ""
            m.node(ident, region, "Service", name, None, 0, a, "h" if off.get(ident) and not n else None, .6, facts=[("Rôle", role), ("En cours", "oui" if on else "non"), *([("Étape", str(message)[:120])] if message else []), ("Échanges en 30 s", n), ("Volume en 30 s", size(moved))])
            m.link("serveur", ident, 8)
            for other in needs:
                m.link(ident, other, 6)
        m.link("s:moteur", "ollama", 6)
        for i in ("llama", "neuronal"):
            if i in m.index:
                m.link("s:moteur", i, 6)

    def _cards(self, m, items, busy):
        """Skills et agents allumés. Trop nombreux, ils cacheraient le reste : un point par thème avec son total, et quelques fiches, comme pour les notes."""
        few, many = CARDS[self.density]
        def card(it, parent, level):
            on = it["name"] in busy
            m.node("skill:" + it["id"], "skills", "Agent" if it["kind"] == "agent" else "Skill", it["name"], parent, level, 1.0 if on else 0.0, w=.32 if it["kind"] == "agent" else .2,
                   facts=[("Sert en ce moment", "oui" if on else "non"), ("Catégorie", it.get("category") or "–"), ("Origine", {"builtin": "livré avec Atlas", "user": "créé par toi", "lib": "importé"}.get(it["origin"], it["origin"]))])
        if len(items) <= few:
            for it in items:
                card(it, "s:skills", 1 if it["kind"] == "agent" else 2)
            return
        used, groups = self.state.skill_select.choices.data["used"], {}
        for it in items:
            groups.setdefault(themes.theme(it["name"], it.get("category") or ""), []).append(it)
        # D'abord ce qui sert, ce qu'on regarde, puis tes créations et les fiches les plus choisies.
        rank = lambda it: (it["name"] not in busy and "skill:" + it["id"] not in self.trace, not self._opened("skill:" + it["id"]), it["origin"] != "user", -used.get(it["id"], 0), it["origin"] != "builtin", it["name"].lower(), it["id"])
        shown, queue = {}, []
        for key, rows in groups.items():
            rows.sort(key=rank)
            if self._opened("theme:" + key, 4):
                shown[key] = many
            queue += [(rank(it)[:5], n, key, it) for n, it in enumerate(rows[:few])]
        queue.sort(key=lambda q: (q[0][:4], q[1], q[2]))         # à égalité, chaque thème en montre autant
        kept = {q[3]["id"] for q in queue[:few]}
        biggest = max(map(len, groups.values()))
        for key, rows in sorted(groups.items(), key=lambda g: list(themes.NAMES).index(g[0])):
            ident, agents, on = "theme:" + key, sum(it["kind"] == "agent" for it in rows), sum(it["name"] in busy for it in rows)
            cards = rows[:shown[key]] if key in shown else [it for it in rows if it["id"] in kept]
            m.node(ident, "skills", "Thème de skills et d'agents", f"{themes.NAMES[key]} ({len(rows)})", "s:skills", 1, on / len(rows) if on else 0.0, w=.3 + .5 * math.sqrt(len(rows) / biggest),
                   facts=[("Skills allumés", len(rows) - agents), ("Agents allumés", agents), ("Servent en ce moment", on), ("Montrés un par un", f"{len(cards)} sur {len(rows)}"), ("Rangement", "d'après les mots du nom et de la catégorie")])
            for it in cards:
                card(it, ident, 1 if it["origin"] == "user" or it["name"] in busy else 2)
        total = sum(n["id"].startswith("skill:") for n in m.nodes)
        self.notes.append(f"{total} skills et agents montrés sur {len(items)} allumés. Double-clique un thème pour en voir plus, ou cherche un nom")

    def title(self, ident):
        """Le titre d'une fiche, seulement quand la personne le demande : la vue elle-même ne l'envoie jamais."""
        found = re.fullmatch(r"note:(\d{1,18})", str(ident))
        if not found:
            return ""
        with contextlib.closing(sqlite3.connect(f"file:{quote(Path(self.state.memory.db).as_posix())}?mode=ro", uri=True, timeout=5)) as c:
            row = c.execute("SELECT title FROM notes WHERE id=?", (int(found[1]),)).fetchone()
        return row[0][:300] if row else ""

    def find(self, text):
        """Un skill ou un agent allumé qui n'est pas dessiné : son identifiant, pour que l'écran puisse y aller."""
        text, skills, best = " ".join(str(text).lower().split())[:100], self.state.skills, None
        for it in list(skills._all().values()) if text else ():
            name = it["name"].lower()
            if text in name and skills.enabled(it):
                score = (name != text, not name.startswith(text), len(name), name, it["id"])
                if best is None or score < best[0]:
                    best = score, it["id"]
        return {"id": "skill:" + best[1] if best else ""}

    def _work(self, m):
        s, self.asking = self.state, {}
        used, last = s.core.work()
        busy = {x for w in used for x in [w["agent"], *w["skills"]] if x}
        skills = s.skills
        self._cards(m, [it for it in list(skills._all().values()) if skills.enabled(it)], busy)
        for w in used:
            ident = "tache:" + hashlib.sha1(w["what"].encode()).hexdigest()[:10]
            m.node(ident, "orch", "Tâche en cours", w["what"][:60], "s:agent" if w["agent"] or w["what"] != "Réponse en cours" else "s:moteur", 0, 1.0, w=.5, facts=[("Agent", w["agent"] or "aucun"), ("Skills", ", ".join(w["skills"]) or "aucun"), ("IA", short(w["model"]) or "–"), *([("Attend", "ta réponse")] if w.get("waiting") else [])], link=8)
            for it in skills._all().values():
                if it["name"] in busy and "skill:" + it["id"] in m.index and (it["name"] == w["agent"] or it["name"] in w["skills"]):
                    m.link(ident, "skill:" + it["id"], 6)
            if w.get("waiting"):
                self.asking[ident] = (branches.WAIT, "Attend ta réponse.")
            if w["model"]:
                self.uses.append((ident, "m:" + w["model"]))
        variants = self.every("variantes", 30, s.evolver.variants.summary, {}) or {}
        for name, (kept, tried) in list(variants.items())[:FAMILIES]:       # les essais gardés de chaque fiche améliorée (v0.87.0)
            m.node("var:" + name, "appr", "Variantes d'un skill", name, "s:evolver", 1, None, "v", .2 + .03 * kept, facts=[("Variantes gardées", kept), ("Essais d'amélioration", tried), ("Activité", UNKNOWN)])
            if "skill:user:skill:" + name in m.index:
                m.link("var:" + name, "skill:user:skill:" + name, 6)
        for r in s.plus.programme.data["repairs"][:12]:                     # les corrections qu'Atlas prépare sur une copie (v0.87.0)
            busy_now = r["state"] in ("travail", "tests")
            m.node("rep:" + r["id"], "orch", "Correction préparée par Atlas", r["title"], "s:agent", 1, 1.0 if busy_now else 0.0, w=.35,
                   facts=[("État", {"travail": "l'agent cherche la cause", "tests": "tests de la copie en cours", "prête": "testée, attend ta décision", "ratée": "n'a pas réussi"}[r["state"]]), ("Installée", "non : toi seul peux le faire"), ("Commencée le", time.strftime("%d/%m/%Y à %H:%M", time.localtime(r["at"])))])
            if r["state"] == "prête" and any(c["id"] == r["copy"] for c in s.plus.programme.data["copies"]):
                self.asking["rep:" + r["id"]] = (branches.WAIT, "Attend ta décision.")
        for t in list(s.plus.tasks.rows):
            m.node("prog:" + str(t.get("id")), "orch", "Tâche programmée", t.get("name", "Tâche"), "s:taches", 1, 0.0, "v" if t.get("on", True) else "h", .3, facts=[("Quand", {"jour": "tous les jours", "semaine": "certains jours", "heures": "toutes les quelques heures", "fois": "une fois"}.get(t.get("kind"), "–"))])
        for t in s.parc.queue.view()["rows"]:
            m.node("parc:" + str(t["id"]), "res", "Travail partagé", t["label"], "s:parc", 1, 1.0 if t["state"] == "encours" else 0.0, w=.4, facts=[("État", "en cours" if t["state"] == "encours" else "en attente"), ("Avancement", pct(t["progress"] or 0))])
            if t["device"]:
                self.uses.append(("dev:" + t["device"], "parc:" + str(t["id"])))

    def _heart(self, m):
        """Ce qui est vraiment à Atlas : son IA, ses réflexes et les réseaux qu'il a créés."""
        m.node("coeur", "coeur", "Cœur d'Atlas", "Atlas", None, 0, None, "v", .7, facts=[("Contient", "l'IA d'Atlas si tu l'as installée, ses réflexes et les réseaux qu'il a créés"), ("Activité", UNKNOWN + " d'un seul bloc : regarde chaque élément")])
        m.link("coeur", "evo:dnge", 6)
        m.link("coeur", "s:reflexes", 6)
        m.link("coeur", "s:conscience", 6)

    def _ia(self, m, held):
        known = self.every("models", 5, self._models, {}) or {}
        info, loaded, neural = known.get("info", {}), dict(known.get("loaded", {})), self.state.engine.neural
        rows = list(known.get("installed", []))
        neural.watched = time.time() + WATCHED
        trace = neural.trace if neural.trace and time.time() - neural.trace_at < 60 else None
        if neural.name and "neuronal" in m.index:
            rows.append({"name": neural.name, "size": 0, "digest": ""})
            loaded[neural.name] = {"engine": "neuronal", "size": 0, "vram": None, "ctx": None}
            if trace:
                experts = next(iter((trace.get("experts") or {}).values()), [])
                info[neural.name] = {"layers": len(trace["layers"]), "experts": len(experts) or None}
        top = max([x["size"] for x in rows] or [1])
        runners = [p for p in self.family if p["name"].lower().startswith(("llama-server", "ollama_llama")) and self.ident[p["pid"]] != "llama"]
        for x in {r["name"]: r for r in rows}.values():
            name, i, on = x["name"], info.get(x["name"]) or {}, loaded.get(x["name"])
            ident = "m:" + name
            place = None if not on or not on["size"] else min(1, (on["vram"] or 0) / on["size"])
            own = name.startswith("atlas-") or name == neural.name
            region = "coeur" if own else "ia"
            if own:
                m.link("coeur", ident, 0)
            m.node(ident, region, "IA d'Atlas" if own else "Modèle d'IA", short(name), None, 0, max(self._rate(ident), 0) if on else 0.0, None if on else "v", .3 + .5 * scale(x["size"], top), facts=[
                ("Chargé en mémoire", "oui" if on else "non"), *([("Part sur la carte graphique", pct(place))] if place is not None else []), ("Paramètres", x.get("parameter_size") or "–"), ("Précision", x.get("quantization_level") or "–"), ("Couches", i.get("layers") or "–"),
                ("Experts par couche", f"{i['experts']}, dont {i.get('used') or '?'} choisis à chaque mot" if i.get("experts") else "aucun : modèle dense"), ("Contexte", on["ctx"] if on and on["ctx"] else "–")])
            if i.get("file") and x["size"]:
                m.node("f:" + ident, "stock", "Fichier d'une IA", "Fichier de " + short(name), None, 1, None, "v", .2 + .5 * scale(x["size"], top), facts=[("Taille", size(x["size"]))])
                m.link(ident, "f:" + ident, 7)
                self.disk("f:" + ident, i["file"], m)
                if on:
                    self.homes[{"llama": "llama", "neuronal": "neuronal"}.get(on["engine"], "ollama")] = i["file"]
            if not on:
                continue
            host = {"llama": "llama", "neuronal": "neuronal"}.get(on["engine"]) or next((self.ident[p["pid"]] for p in runners if i.get("file") and Path(i["file"]).name in " ".join(self._command(p["pid"], p["created"]))), "ollama")
            m.link(ident, host, 8)
            mine = trace if on["engine"] == "neuronal" else None
            fresh = bool(mine) and time.time() - neural.trace_at < 2
            change = [v for v in (mine or {}).get("layers", []) if v is not None]
            high, before = max(change or [1]) or 1, None
            wide = bool(i.get("experts")) and (i["layers"] or 0) * i["experts"] <= MAX_EXPERTS
            for n in range(min(int(i.get("layers") or 0), 200)):
                layer = f"couche:{name}:{n}"
                v = mine["layers"][n] if mine and n < len(mine["layers"]) else None
                m.node(layer, region, "Couche neuronale", f"Couche {n}", ident, 1, None if v is None else (v / high if fresh else 0.0), "v" if v is None else None, .3, facts=[
                    ("Modèle", short(name)), ("Activité", f"change le signal de {pct(v)}" if v is not None else UNKNOWN + " : le moteur ne la donne pas"), ("Largeur", i.get("width") or "–"), ("Têtes d'attention", i.get("heads") or "–"), ("Experts", i.get("experts") or "aucun")])
                if before:
                    m.link(before, layer, 5)
                before = layer
                counts = ((mine or {}).get("experts") or {}).get(str(n)) or []
                if i.get("experts") and (wide or self._opened(layer)):
                    most = max(counts or [0]) or 1
                    for e in range(min(int(i["experts"]), 256)):
                        c = counts[e] if e < len(counts) else None
                        m.node(f"expert:{name}:{n}:{e}", region, "Expert", f"Expert {e}", layer, 2, None if c is None else (c / most if fresh else 0.0), "v" if c is None else None, .14, facts=[("Couche", n), ("Choisi par le routeur", f"{c} fois dans le dernier relevé" if c is not None else UNKNOWN + " : le moteur ne dit pas quels experts il choisit")])

    def _routes(self, m):
        """v0.81.0 : les chemins qu'Atlas s'est créés (routes.py). Seulement ceux qui servent ou sont à l'essai, reliés à ce qu'ils raccourcissent."""
        for r in self.state.routes.rows():
            if r["state"] not in ("active", "essai"):
                continue
            ident = "route:" + r["id"]
            won = "Pas encore mesuré" if r["won"] is None else f"{r['won']:.1f} s sur {r['usual']:.1f} s".replace(".", ",")
            m.node(ident, "routes", r["shape"], r["name"], None, 0, self._rate(ident), None, .55,
                   facts=[("Rôle", r["does"]), ("État", "En service" if r["state"] == "active" else f"À l'essai : {min(r['tries'])} comparaisons sur {r['need']}"), ("Temps gagné", won), ("Utilisée", f"{r['uses']} fois"), *([("Pour", r["label"])] if r["label"] else [])])
            for end in r["ends"]:
                m.link(ident, end, 12)

    def _learning(self, m):
        from ..conscience import NETS
        from ..reflexes import BUCKETS, TASKS
        r = self.state.plus.reflexes
        self.births = {"ready": False, "why": "Une partie des réseaux n'a pas pu être lue."}      # remplacé plus bas, si tout se passe bien
        for task, (name, usual, how) in TASKS.items():
            s = r.state["tasks"][task]
            net, ident = r.net(task, s["active"]), "reflexe:" + task
            at, hidden, out = r.seen.get(task, (0, [], []))
            fresh = max(0.0, 1 - (time.time() - at) / 5) if at else 0.0
            m.node(ident, "coeur" if net else "appr", "Petit réseau (Conscience)" if task in NETS else "Petit réseau (Réflexes)", name, "s:conscience" if task in NETS else "s:reflexes", 0 if net else 1, max(self._rate(ident), 1.0 if r.busy == name else 0), None if net else "h", .5 if net else .3,
                   facts=[("Exemples recueillis", len(r.data[task])), ("Poids", net.size if net else "pas encore entraîné"), ("Dernier calcul", time.strftime("%H:%M:%S", time.localtime(at)) if at else "aucun depuis l'ouverture")])
            for source, _ in net.links if net else ():     # v0.83.0 : il écoute la réponse de cet autre réseau
                m.link("reflexe:" + source, ident, 10)
            if net:
                m.node(f"{ident}:entree", "coeur", "Couche d'entrée", f"Entrée ({BUCKETS} cases)", ident, 1, fresh, w=.35, facts=[("Rôle", "Reçoit les mots, transformés en numéros de case")])
                for j in range(net.h):
                    v = hidden[j] if j < len(hidden) else None
                    m.node(f"{ident}:n{j}", "coeur", "Neurone", f"Neurone {j}", ident, 2, None if v is None else v * fresh, "v" if v is None else None, .2, facts=[("Dernière activation", UNKNOWN if v is None else f"{v:.2f}".replace(".", ","))])
                    m.link(f"{ident}:entree", f"{ident}:n{j}", 5)
                for j, label in enumerate(net.labels):
                    v = out[j] if j < len(out) else None
                    m.node(f"{ident}:s{j}", "coeur", "Neurone de sortie", str(label), ident, 2, None if v is None else v * fresh, "v" if v is None else None, .25, facts=[("Dernière probabilité", pct(v))])
                    for k in range(net.h):
                        m.link(f"{ident}:n{k}", f"{ident}:s{j}", 5)
        study = self.every("apprentissage", 3, lambda: self.state.evolution.progress(), None)
        if study:                               # la grande IA apprend : la couche affichée est celle qui vient vraiment d'être lue
            m.node("evo:grande", "appr", "Grande IA qui apprend", study["base"], "s:evolutive", 0, 1.0, w=.7, facts=[("Étape", study["message"]), ("Avancement", study["last"] or "démarrage"), ("Lieu", study["target"])])
        evo = self.every("networks", 8, self._networks, {}, keep=True) or {}
        status = (self.slow.get("evo") or (0, {}))[1] or {}
        guard = status.get("guardian") or {}
        running = bool(status.get("worker_alive") and guard.get("fresh") and guard.get("state")=="actif")
        attempts = evo.get("attempts",[])
        comps = {r["domain"]:r for r in evo.get("competences",[])}
        from ..evolutive.exercises import DOMAINS
        study = [a for a in attempts if a["split"]=="train"]
        exam = [a for a in attempts if a["split"]=="sealed"]
        total = lambda rows: sum(r["n"] for r in rows)
        correct = lambda rows: sum(r["ok"] or 0 for r in rows)
        research = evo.get("anre",{})
        engine_facts = {
            "acee":[("Exercices résolus",f"{correct(study)} / {total(study)} justes (symbolique)"),
                    ("Examens",f"{correct(exam)} / {total(exam)} justes"),("Domaines",len(DOMAINS)),
                    ("Compétences autonomes validées",sum(c["state"]=="compétence autonome validée" for c in comps.values()))],
            "dnge":[("Réseaux retenus",sum(n["state"]=="actif" for n in evo.get("nets",[]))),("Exercices inventés",evo.get("invented",0))],
            "anre":[("Expériences",research.get("essais",0)),("Améliorations confirmées",research.get("confirmés",0)),("Durée cumulée",f"{research.get('durée_s',0):.1f} s")]}
        def working(t):
            return running and t["id"] == evo.get("current_task") and t["state"]=="running"
        for key, name, role in (("acee", "ACEE", "Étudie et se teste"), ("dnge", "DNGE", "Crée et fait grandir des réseaux"), ("anre", "ANRE", "Compare des architectures")):
            now = [t for t in evo.get("tasks", []) if (t["kind"].startswith(key) or key=="dnge" and t["kind"]=="atlas.expert") and t["state"] == "running"]
            on = any(working(t) for t in now)
            m.node("evo:"+key,"appr","Moteur évolutif",name,"s:evolutive",0,1.0 if on else 0.0,None if status.get("active") else "h",.5,
                   facts=[("Rôle",role),("En cours",now[0]["kind"] if on else "en pause" if now else "rien"),
                          ("Guardian",guard.get("state","non mesuré")), *engine_facts[key]])
        # Tous les domaines existent dans le programme, sans inventer des compétences.
        for domain in DOMAINS:
            c = comps.get(domain,{})
            train = [r for r in study if r["domain"]==domain]
            sealed = [r for r in exam if r["domain"]==domain]
            m.node("acee:domain:"+domain,"appr","Compétence ACEE",domain,"evo:acee",1,None,"v",.24,
                   facts=[("État",c.get("state","non acquis")),("Niveau",c.get("level",1)),
                          ("Entraînement",f"{correct(train)} / {total(train)}"),("Examen",f"{correct(sealed)} / {total(sealed)}"),("Activité",UNKNOWN)])
        task_names = {n["domain"] for n in evo.get("nets", [])}
        from ..evolutive.tasks_data import TASKS as NEURAL_TASKS
        task_names.update(NEURAL_TASKS)
        for t in evo.get("tasks", []):
            key = t["kind"].split(".")[0]
            parent = "evo:dnge" if t["kind"]=="atlas.expert" else "evo:"+key if "evo:"+key in m.index else "s:evolutive"
            p = json.loads(t.get("payload") or "{}")
            domain = p.get("task") or p.get("domain")
            # Les tâches présentes sont réelles ; aucun texte de discussion n'est publié.
            facts = [("État","en calcul" if working(t) else "suspendue / reprise en attente" if t["state"]=="running" else "en attente")]
            if domain and (domain in DOMAINS or domain in task_names or domain=="machines"):
                facts.append(("Matière",domain))
            ident = f"evot:{t['id']}"
            m.node(ident,"appr","Tâche d'apprentissage",t["kind"],parent,1,1.0 if working(t) else 0.0,w=.3,facts=facts)
            if t["kind"]=="atlas.expert" and isinstance(p.get("network"),int):
                m.link(ident,f"dnge:{p['network']}",6)
            elif domain:
                for net in evo.get("nets",[]):
                    if net["state"]=="actif" and net["domain"]==domain:
                        m.link(ident,f"dnge:{net['id']}",6)
                if domain in DOMAINS:
                    m.link(ident,"acee:domain:"+domain,6)
        serving = {n["domain"]: f"dnge:{n['id']}" for n in evo.get("nets", []) if n["state"] == "actif"}
        for n in evo.get("nets", []):
            ident, on, young = f"dnge:{n['id']}", n["state"] == "actif", sum(n["nouveaux"].values())
            grown, was, score = n["metrics"].get("neurones_ajoutés"), n["metrics"].get("avant"), n["metrics"].get("test_scellé")
            change = [] if not grown else [("Neurones gagnés" if grown > 0 else "Neurones retirés", f"{abs(grown)} à la dernière étape")]
            marks = [] if score is None else [("Examen", pct(score) + (f", contre {pct(was)} avant" if was is not None else ", premier score"))]
            u = n.get("usage",{})
            doing = any(t["kind"]=="atlas.expert" and working(t) and json.loads(t.get("payload") or "{}").get("network")==n["id"] for t in evo.get("tasks",[]))
            activity = max(1.0 if doing else 0.0,self._rate(ident)) if doing or self._rate(ident)>0 else None
            activity = activity if on else 0.0
            from ..evolutive import curriculum
            matter = n["domain"].split("-")[1] if n["domain"].startswith("inv-") else None
            linked = (matter,) if matter else curriculum.network_matters(n["domain"])
            domains = sorted({d for mat in linked for d in curriculum.acee_domains(mat)})
            if on:
                for domain in domains:
                    m.link("acee:domain:"+domain, ident, 5)
            metrics = n["metrics"]
            info = [("Consultations du résultat (depuis 0.65)",u.get("consulted",0)),("Réponses réellement utilisées",u.get("used",0)),
                    ("Précalcul vérifié",f"{u['correct']} / {u['tested']} réponses correctes" if u.get("tested") is not None else "pas encore mesuré"),
                    ("Disponible dans le chat","oui" if u.get("ready") and status.get("config",{}).get("expert_chat") and status.get("mode") in ("hybride","autonomie","strict","évolution") else "non"),
                    ("Dernière utilisation",time.strftime("%d/%m/%Y %H:%M",time.localtime(u["last_used"])) if u.get("last_used") else "aucune enregistrée"),
                    ("Durée de l'entraînement",f"{metrics['durée_s']} s" if metrics.get("durée_s") is not None else UNKNOWN),
                    ("RAM estimée à l'entraînement",f"{metrics['ram_estimée_mib']} Mio (estimation)" if metrics.get("ram_estimée_mib") is not None else UNKNOWN),
                    ("VRAM individuelle",UNKNOWN),("Pas d'entraînement",metrics.get("pas",UNKNOWN)),
                    ("Lecture des neurones","voir la couche ; une sortie non nulle n'est pas une preuve d'utilité")]
            chat = n["id"] == evo.get("chat")
            if chat:                                    # ses réponses sont comptées à part de celles des experts précalculés
                info[:4] = [("Sert dans le chat", f"{evo.get('served', 0)} réponse(s) jusqu'ici")]
            m.node(ident, "coeur" if on else "appr", ("Réseau pour choisir les machines" if n["domain"] == "machines" else "Réseau qui sert dans le chat" if chat else "Réseau créé par Atlas") if on else "Réseau désactivé" if n["state"]=="éteint" else "Essai non retenu" if n["state"] == "rejeté" else "Ancien réseau remplacé",
                   n["titre"] if on else f"{n['name']} v{n['version']}", "coeur" if on else "evo:dnge", 0 if on else 2, activity, ("a" if activity else "v") if on else "h", .25 + .3 * scale(n["params"] * 4, 4 << 20), born=n["created"] if young else 0, neurons=n["neurones"] or 0, fresh=young, history=n.get("history",[]),
                   facts=[("Sait faire", n["titre"]), ("Neurones", n["neurones"]), *([("Nouveaux neurones", f"{young} depuis moins de 24 heures")] if young else []), *[("Relié à", x["titre"]) for x in n["liens"]], *change, *marks, ("Entraîné par", n["machine"]), ("Né le", time.strftime("%d/%m/%Y à %H:%M", time.localtime(n["created"]))), ("Paramètres", n["params"]), ("Nom technique", f"{n['name']} v{n['version']}"), ("État", "en service" if on else n["state"]), ("Origine", n["origin"]), ("Activité", "précalcul en cours" if doing else ("demande reconnue à l'instant" if chat else "échange de résultat observé") if activity else UNKNOWN + " entre deux tâches"), *info])
            if on:
                m.link("evo:dnge", ident, 1)
            for x in n["liens"] if on else []:          # une vraie liaison : ce réseau contient une copie de ce que l'autre avait appris
                if x["domaine"] in serving:
                    m.link(ident, serving[x["domaine"]], 9)
            before = None
            for j, layer in enumerate(n["layers"] if on else []):
                c, new = f"{ident}:{j}", n["nouveaux"].get(j, 0)
                trace = n.get("activation",{}).get(j)
                measured = [("Sorties non nulles",f"{trace['seen']} / {trace['total']} sur {trace['examples']} exemples du précalcul"),
                            ("Sorties proches de zéro",trace["total"]-trace["seen"]),("Mesure","échantillon, pas une activité en direct")] if trace else [("Activations","non mesurées")]
                m.node(c, "coeur", "Couche d'un réseau créé par Atlas", "Liaison : " + layer["liaison"] if layer.get("liaison") else str(layer.get("op", "couche")), ident, 1, None, "v", .25, born=n["created"] if new else 0, neurons=layer["neurones"], fresh=new,
                       facts=[("Neurones", layer["neurones"]), *([("Nouveaux neurones", new)] if new else []), *[(k, v) for k, v in layer.items() if k != "neurones"][:6], ("Activité", UNKNOWN), *measured])
                if before:
                    m.link(before, c, 5)
                before = c
        self._families(m, evo.get("familles", []), serving)
        self._announce(evo)

    def _families(self, m, rows, serving):
        """Les familles d'architectures d'ANRE (v0.87.0). Trop nombreuses, celles qui cherchent encore passent d'abord ; le reste est compté."""
        drawn = sorted(rows, key=lambda f: (f["état"] == "arrêtée", -f["validation"]))[:FAMILIES]
        for f in drawn:
            m.node(f"fam:{f['tâche']}:{f['id']}", "appr", "Famille d'architectures", f"{f['nom']} ({f['titre']})", "evo:anre", 1, None, "h" if f["état"] == "arrêtée" else "v", .2 + .05 * min(8, f["membres"]),
                   facts=[("Exercice", f["titre"]), ("Architectures", f["membres"]), ("Meilleure note", pct(f["validation"]) + " en validation"), ("État", {"jeune": "nouvelle, protégée", "active": "cherche encore", "arrêtée": "ne progresse plus"}[f["état"]]),
                          ("Nées d'un croisement", f["croisées"]), ("Fondée à la génération", f["née"]), ("Activité", UNKNOWN)])
        for f in drawn:
            ident = f"fam:{f['tâche']}:{f['id']}"
            if f["tâche"] in serving:
                m.link(ident, serving[f["tâche"]], 5)
            for other in f["avec"]:                     # un croisement réel entre ces deux familles
                if f"fam:{f['tâche']}:{other}" in m.index:
                    m.link(ident, f"fam:{f['tâche']}:{other}", 9)
        if len(rows) > len(drawn):
            self.notes.append(f"{len(drawn)} familles d'architectures montrées sur {len(rows)}")

    def _announce(self, evo):
        """Résumé des neurones créés, et une ligne au tableau quand un réseau entre en service pendant qu'on regarde."""
        nets = [n for n in evo.get("nets", []) if n["state"] == "actif"]
        status = (self.slow.get("evo") or (0, {}))[1]
        rows = [{"id": f"dnge:{n['id']}", "name": n["titre"], "neurons": n["neurones"] or 0, "fresh": sum(n["nouveaux"].values()), "born": round(n["created"]), "grown": n["origin"].startswith("croissance"), "links": [x["titre"] for x in n["liens"]], "joined": n["origin"] == "croissance : relier" and bool(n["liens"]), "score": n["metrics"].get("test_scellé")} for n in nets]
        self.births = {"ready": "nets" in evo and "active" in status, "why": self._why(), "active": bool(status.get("active")), "making": any(t["state"] == "running" and t["kind"].startswith(("dnge", "anre")) for t in evo.get("tasks", [])),
                       "nets": len(rows), "neurons": sum(r["neurons"] for r in rows), "links": sum(len(r["links"]) for r in rows), "fresh": sum(r["fresh"] for r in rows), "rows": sorted((r for r in rows if r["fresh"]), key=lambda r: -r["born"])}
        if "nets" not in evo:
            return
        known, self.known = self.known, {r["id"] for r in rows}
        for r in rows if known is not None else []:
            if r["id"] not in known and r["fresh"]:
                paquets.emit("APP", "evo:dnge", r["id"], f"{r['name']} : {'réseau relié à « ' + r['links'][-1] + ' »' if r['joined'] else 'réseau agrandi' if r['grown'] else 'nouveau réseau'}, {r['neurons']} neurones")

    def _memory(self, m):
        base = self.every("base", 6 if self._opened("table:notes") or self._opened("table:messages") or self._opened("cog:memory") else 5 if self.state.sense.running else 20, self._base, {}, keep=True) or {}
        if base and base.get("density") != self.density:
            self.slow.pop("base", None)
        tables = base.get("tables", {})
        m.node("db:atlas", "mem", "Base de connaissances", "Base de connaissances", "s:memoire", 0, self._rate("db:atlas"), w=.8, facts=[("Tables", len(tables)), ("Notes", tables.get("notes", "–")), ("Messages", tables.get("messages", "–")), ("Écritures en 30 s", BUS.recent("db:atlas", 30)[0])], link=6)
        for name, n in tables.items():
            m.node("table:" + name, "mem", "Table", name, "db:atlas", 1, None, "v", .15 + .5 * min(1, math.log10(1 + n) / 5), facts=[("Lignes", n), ("Activité", UNKNOWN + " table par table")])
        m.node("cog:memory", "mem", "Mémoire cognitive", "Mémoire cognitive ACEE", "s:memoire", 1, None, facts=[("Détail", "Double-clique pour lire les relations enregistrées ; aucun texte privé")])
        cognitive = base.get("cognitive")
        if cognitive:
            for f in cognitive["facts"]:
                ident = f"cog:fact:{f['id']}"
                m.node(ident, "mem", "Fait cognitif", f"Fait {f['id']}", "cog:memory", 2, None, w=.2,
                       facts=[("Confiance enregistrée", f["confidence"]), ("Validations", f["validations"]), ("Réfutations", f["refutations"]), ("État", f["status"])])
                for cid in (f["sid"], f["oid"]):
                    if cid is not None:
                        concept = f"cog:concept:{cid}"
                        m.node(concept, "mem", "Concept", f"Concept {cid}", "cog:memory", 2, None, w=.2)
                        m.link(ident, concept, 6)
            if cognitive["count"] > len(cognitive["facts"]):
                self.notes.append(f"{len(cognitive['facts'])} faits cognitifs récents sur {cognitive['count']}")
        for kind, total in base.get("kinds", []):
            ident = "notetype:" + hashlib.sha1(kind.encode()).hexdigest()[:16]
            m.node(ident, "mem", "Catégorie de fiches", kind, "table:notes", 2, None, w=.4, facts=[("Fiches totales", total)])
            if kind in base.get("rest", {}):
                self.grains[ident] = base["rest"][kind]
        for mid, chat, role in base.get("messages", []):
            ident = f"chat:{chat}"
            m.node(ident, "mem", "Discussion", f"Discussion {chat}", "table:messages", 2, None, facts=[("Contenu", "jamais montré ici")])
            m.node(f"msg:{mid}", "mem", "Message", f"Message {mid}", ident, 2, None, w=.1, facts=[("Rôle", "Utilisateur" if role == "user" else "Assistant"), ("Contenu", "jamais montré ici")])
        real = base.get("density") == "max"
        if real:
            for ident, n in (("table:personal_facts", tables.get("personal_facts", 0)), ("table:messages", tables.get("messages", 0) - len(base["messages"])), ("cog:memory", base["facts"] - len((cognitive or {}).get("facts", [])))):
                if n > 0:
                    self.grains[ident] = [n, n]
        self.stored = sum(tables.get(k, 0) for k in ("notes", "personal_facts", "messages")) + base.get("facts", 0) if real else 0
        if not real and base.get("messages") and tables.get("messages", 0) > len(base["messages"]):
            self.notes.append(f"{len(base['messages'])} messages récents montrés sur {tables['messages']}")
        done = base.get("index")
        for nid, kind, length, at, off in base.get("notes", []):
            known = None if done is None or off else done.get(nid) == at
            if known is False:
                self.pale.add(f"note:{nid}")
            m.node(f"note:{nid}", "mem", "Note", f"Note {nid}", "table:notes", 2, self._rate(f"note:{nid}"), w=.08 + .2 * scale(length, 200_000), facts=[("Type", kind), ("Longueur", f"{length} caractères"), ("Modifiée le", time.strftime("%d/%m/%Y à %H:%M", time.localtime(at))), ("Contenu", "jamais montré ici"), *([] if known is None else [("Index", "à jour" if known else "pas encore")])])
            # Relation réelle : cette fiche appartient à cette catégorie.
            m.link("notetype:" + hashlib.sha1(kind.encode()).hexdigest()[:16], f"note:{nid}", 0)
        if not real and tables.get("notes", 0) > len(base.get("notes", [])):
            self.notes.append(f"{len(base['notes'])} notes les plus récentes montrées sur {tables['notes']}")

        index = self.state.sense.progress()
        if index["on"] and index["total"]:
            if not real:                                  # en qualité maximale, chaque fiche a déjà son point : l'index ne les redessine pas
                self.grains["s:index"] = [index["total"], index["done"]]
            m.nodes[m.index["s:index"]]["f"].append(("Textes indexés", f"{index['done']} sur {index['total']}"))
        sense, most = self.state.sense, WORDS[self.density]
        self._lexicon(m, self.every("lexique", 30, lambda: (most, branches.lexicon(sense, most)), None))

    def _lexicon(self, m, words):
        """Les mots que l'index a trouvés souvent ensemble, et ceux que la personne a reliés."""
        if not words:
            return
        if words[0] != WORDS[self.density]:
            self.slow.pop("lexique", None)
        words = words[1]
        if not words["rows"]:
            return
        m.node("lex", "lex", "Lexique", "Lexique", None, 0, self._rate("lex"), w=.6, facts=[("Mots reliés", words["total"]), ("Montrés", len(words["rows"])), ("D'où il vient", "les mots souvent écrits ensemble dans tes fiches et tes pages, et ceux que tu as reliés")])
        m.link("s:index", "lex", 6)
        for word, head, links, mine in words["rows"]:
            ident = branches.mark(word)
            m.node(ident, "lex", "Mot du lexique", word, branches.mark(head) if head else "lex", 2 if head else 1, self._rate(ident), w=.16 + .3 * min(1, links / 12) + (.1 if mine else 0),
                   facts=[("Mots liés", links), ("Relié par toi", "oui" if mine else "non")], link=11 if head else 0)
        for a, b in words["links"]:
            m.link(branches.mark(a), branches.mark(b), 11)
        more = words["total"] - len(words["rows"])
        if self.density == "max":
            self.stored += words["total"]
            if more > 0:
                self.grains["lex"] = [more, more]
        elif more > 0:
            self.notes.append(f"{len(words['rows'])} mots du lexique montrés sur {words['total']}")

    def _network(self, m):
        s, now = self.state, time.monotonic()
        nets = systeme.interfaces() if self.net is None or now - self.net[0] > 1.8 else None
        if nets is not None:
            old = self.net
            self.net = (now, nets, {n: tuple(max(0, x - y) / (now - old[0]) for x, y in zip(v[:2], old[1][n])) if old and n in old[1] else (None, None) for n, v in nets.items()})
        for n, (got, sent) in self.net[2].items():
            rate, full = None if got is None else got + sent, (self.net[1][n][2] or 1000) * 125_000
            m.node("if:" + n, "res", "Carte réseau", n, None, 0, None if rate is None else scale(rate, full), w=.6, facts=[("Reçu", UNKNOWN if got is None else size(got) + "/s"), ("Envoyé", UNKNOWN if sent is None else size(sent) + "/s"), ("Mesure", "tout le PC, pas seulement Atlas")], bars=[("Réseau", None if rate is None else min(100, 100 * rate / full))])
        rows = self.every("links", 3, self._links, []) or []
        owner = {port: pid for pid, port, ip, _ in rows if ip is None}
        ends = {(port, other): pid for pid, port, ip, other in rows if ip and ip.startswith(("127.", "::1"))}
        for pid, port, ip, other in rows:
            me = self.ident.get(pid)
            if not me:
                continue
            if ip is None:
                n = sum(1 for p, q, i, _ in rows if q == port and i)
                m.node(f"port:{port}", "res", "Port ouvert", f"Port {port}", None, 1, min(1.0, n / 4), w=.3, facts=[("Programme", me if not me.startswith("p:") else pid), ("Connexions ouvertes", n)])
                m.link(me, f"port:{port}", 4)
            elif ip.startswith(("127.", "::1")):
                peer = self.ident.get(ends.get((other, port)))
                if peer and peer != me and other in owner:
                    m.link(me, peer, 4)
            else:
                ident = "ip:" + hashlib.sha1(f"{ip}:{other}".encode()).hexdigest()[:10]
                m.node(ident, "res", "Serveur distant", f"{veiled(ip)}:{other}", None, 1, None, "a", .3, facts=[("Connexion", "ouverte"), ("Volume", UNKNOWN + " par connexion")])
                m.link(me, ident, 4)
        for node, at in list(BUS.hosts.items()):
            if time.time() - at < 120:
                m.node(node, "res", "Site contacté", node[5:], "s:web", 1, self._rate(node), w=.4, facts=[("Dernier échange", time.strftime("%H:%M:%S", time.localtime(at)))], link=4)
        s.core.refresh()
        devices = s.core.devices()
        self._others(m, devices)
        for d in devices:
            if "dev:" + d["id"] in m.index:               # un PC : déjà dessiné, avec sa 3D
                continue
            v = d["gpu"] if d["gpu"] is not None else d["cpu"] if d["cpu"] is not None else d.get("atlas")
            m.node("dev:" + d["id"], "res", "Appareil", d["name"], None, 0, None if v is None else v / 100, "h" if not d["connected"] else "a" if d["state"] == "calcule" else "v", .65, facts=[("État", d["label"]), *([("Travail", d["work"])] if d["work"] else []), ("Processeur", pct(None if d["cpu"] is None else d["cpu"] / 100)), *[("Mesuré", f) for f in d.get("facts") or []]],
                   bars=[("CPU", d["cpu"]), ("GPU", d["gpu"]), ("RAM", d["ram"]), ("VRAM", d.get("vram"))])
            m.link({"telephone": "s:telephone", "expert": "s:reseau", "tailscale": "s:telephone"}.get(d["via"], "s:parc"), "dev:" + d["id"], 4)
        for t in s.parc.queue.view()["rows"]:
            ident = "parc-task:"+t["id"]
            active = t["state"]=="encours"
            facts = [("Type",t["kind"]),("État","en cours" if active else "en attente"),
                     ("Progression",pct(t["progress"])),("Choix",t.get("reason") or "en attente d'un appareil compatible")]
            m.node(ident,"res","Tâche distribuée",t["kind"],"s:parc",1,None if active else 0.0,"a" if active else "v",.3,facts=facts)
            if active:
                m.link(ident,"serveur" if t["device"]=="pc" else "dev:"+t["device"],2)
        owner = {}                                              # v0.79.0 : chaque plugin installé, avec son état réel. Rien ne bouge sans un vrai échange.
        for p in self._plugins():
            ident, busy = "plug:" + p["id"], p["state"] in ("travail", "installation")
            rate = max([self._rate(ident), *[self._rate("mcp:" + c) for c in p["connectors"]], 1.0 if busy else 0.0])
            words = {"travail": "travaille", "veille": "en veille", "bloque": "bloqué", "eteint": "éteint", "installation": "installation en cours"}[p["state"]]
            m.node(ident, "res", "Plugin", p["title"], "s:connecteurs", 1, rate, "h" if p["state"] == "eteint" and not rate else None, w=.55, link=4,
                   facts=[("État", words), ("Version", p["version"]), ("Utilisations", p["uses"]), ("Connecteurs", len(p["connectors"])), ("Skills et agents", p["skills"] + p["agents"]), ("Savoir-faire appris", p["lessons"])])
            if p["state"] == "bloque":
                self.asking[ident] = (branches.WAIT, "Attend sa clé.") if p["why"] else (branches.STOP, "Son dernier essai a échoué. Le détail est dans « Plugins ».")
            if p["lessons"]:
                m.link(ident, "s:memoire", 5)
            if p["skills"] + p["agents"]:
                m.link(ident, "s:skills", 5)
            owner.update({c: ident for c in p["connectors"]})
        for c in s.connectors.cfg["servers"]:
            if c.get("enabled"):
                m.node("mcp:" + c["id"], "res", "Connecteur", c["name"], owner.get(c["id"], "s:connecteurs"), 2 if c["id"] in owner else 1, self._rate("mcp:" + c["id"]), w=.4, link=4)
        from ..connexions import CONNEXIONS
        for conn in CONNEXIONS.values():
            if s.online.config.get("enabled") and s.online.ready(conn):
                m.node("ia:" + conn.id, "res", "IA en ligne", conn.label, "s:enligne", 1, self._rate("ia:" + conn.id), w=.45, link=4)

    def _plugins(self):
        try:
            return self.state.plus.plugins.map()
        except Exception:                                       # un registre en cours d'écriture n'éteint pas la vue
            return []

    def _others(self, m, devices):
        """Chaque PC relié, avec sa propre petite 3D. Sans carte reçue (Atlas plus ancien, ou simple programme de calcul), seulement ce que le mini-datacenter mesure."""
        exchange, rows = self.state.parc.exchange, {d["id"]: d for d in devices if d["via"] == "parc" and (d["kind"] in ("pc", "portable") or d["id"] in self.state.parc.exchange.maps)}   # v0.79.2 : un PC avec batterie ou onduleur est « portable »
        self.empty = {}
        for link, name, on, here, _ in exchange.linked():
            if link == "chez":
                rows[link] = {"id": link, "name": name, "cpu": None, "gpu": None, "ram": None, "vram": None, "connected": on and here, "state": "pret" if on and here else "absent", "label": "Connecté" if on and here else "Pas connecté", "work": "", "facts": []}
        for i, d in rows.items():
            root, (at, card) = "dev:" + i, exchange.maps.get(i, (0, {}))
            fresh, on = time.time() - at < 150, d["connected"]
            card = card if not card or not on or fresh else {**card, **dict.fromkeys(("cpu", "gpu", "ram", "vram")), "coeurs": []}
            has, off = card.get("nombres", {}), None if on else "h"
            if on and not card:                            # v0.79.2 : dire quoi faire, au lieu d'un PC vide sans explication
                self.empty[root] = exchange.why_empty(i)
            now = {k: d.get(k) if d.get(k) is not None else card.get(k) if fresh else None for k in ("cpu", "gpu", "ram", "vram")}
            top = max([v for v in (now["cpu"], now["gpu"]) if v is not None] or [None], key=lambda v: v or 0)
            busy = on and (d["state"] == "calcule" or fresh and card.get("travaille"))
            m.node(root, "pcs", "Ordinateur relié", d["name"], None, 0, None if top is None or not on else top / 100, off or ("a" if busy else "v"), 1, facts=[("État", ("Au travail" if busy else d["label"])), *([("Travail", d["work"])] if d["work"] else []), *[("Mesuré", f) for f in d.get("facts") or []],
                   ("Sa 3D", "reçue " + time.strftime("le %d/%m à %H:%M", time.localtime(at)) if card else "pas encore reçue. " + self.empty.get(root, "Ce PC est éteint.")), ("Contenu", "des nombres seulement, pour ce que ce PC accepte de partager")],
                   bars=[("CPU", now["cpu"]), ("GPU", now["gpu"]), ("RAM", now["ram"]), ("VRAM", now["vram"])])
            m.link("s:reseau" if i == "chez" else "s:parc", root, 4)
            wide = any(k == root or k.startswith(root + "/") for k in self.open if self._opened(k))
            part = lambda key, kind, name, value=None, **kw: m.node(f"{root}/{key}", "pcs", kind, name, kw.pop("parent", root), kw.pop("level", 1), None if value is None or not on else value / 100, off or ("v" if value is None else None), **kw)
            if now["cpu"] is not None or card:
                part("calcul", "Processeur", "Processeur", now["cpu"], w=.6, bars=[("CPU", now["cpu"])])
                for n, v in enumerate(card.get("coeurs", []) if wide else []):
                    part(f"calcul/{n}", "Cœur CPU", f"Cœur {n}", v, parent=f"{root}/calcul", level=2, w=.3)
            if now["gpu"] is not None:
                part("gpu", "Carte graphique", "Carte graphique", now["gpu"], w=.6, bars=[("GPU", now["gpu"]), ("VRAM", now["vram"])])
            groups = [("coeur", "Neurones d'Atlas", sum(has.get("neurones", [])), [(f"Réseau {n + 1}", v) for n, v in enumerate(has.get("neurones", [])[:40])]),
                      ("mem", "Mémoire", sum(has.get(k, 0) for k in branches.NUMBERS), [(name, has[k]) for k, name in branches.NUMBERS.items() if has.get(k)]),
                      ("skills", "Skills et agents", sum(has.get("skills", {}).values()), [(themes.NAMES[k], v) for k, v in has.get("skills", {}).items()]), ("lex", "Lexique", has.get("lexique", 0), [])]
            for key, name, total, kids in groups:
                if not total:
                    continue
                ident, lit = f"{root}/{key}", total
                index = card.get("index") if key == "mem" else None
                if index and index[1]:
                    lit = round(total * index[0] / index[1])
                part(key, name, name, w=.5, facts=[("Nombre", total), *([("Textes indexés", f"{index[0]} sur {index[1]}")] if index else [])])
                self.grains[ident] = [total, lit]
                for n, (label, v) in enumerate(kids if wide else []):
                    part(f"{key}/{n}", name, f"{label} ({v})", parent=ident, level=2, w=.2 + .4 * math.sqrt(v / max(x for _, x in kids)))

    def volume(self, path):
        """Le lecteur qui contient ce fichier."""
        best = max((d["id"] for d in self.drives if os.path.normcase(str(path)).startswith(os.path.normcase(d["id"]))), key=len, default=None)
        return "vol:" + best if best else ""

    def disk(self, ident, path, m, weight=None):
        """Relie un fichier au lecteur qui le contient."""
        best = self.volume(path)
        if best:
            m.link(ident, best, 7, weight)

    def _storage(self, m):
        now = time.monotonic()
        full = max([d["total"] for d in self.drives] or [1])
        for d in self.drives:
            m.node("vol:" + d["id"], "stock", "Lecteur", "Disque " + d["id"].rstrip("\\"), None, 0, None, "v", .4 + .5 * d["total"] / full, facts=[("Occupé", f"{size(d['used'])} sur {size(d['total'])}"), ("Activité", "mesurée par disque physique")], bars=[("Stockage", d["percent"])])
        try:
            io = systeme.psutil.disk_io_counters(perdisk=True) if systeme.psutil else {}
        except (OSError, RuntimeError):
            io = {}
        old, self.io = self.io, (now, io)
        for name, c in (io or {}).items():
            if os.name != "nt" and re.search(r"(^loop|^ram|\d$)", name):
                continue
            b, span = old[1].get(name) if old else None, now - old[0] if old else 0
            busy = min(1.0, max(0, c.read_time + c.write_time - b.read_time - b.write_time) / 1000 / span) if b and span > 0 else None
            rate = max(0, c.read_bytes + c.write_bytes - b.read_bytes - b.write_bytes) / span if b and span > 0 else None
            m.node("io:" + name, "stock", "Disque physique", "Disque physique " + re.sub(r"\D+", "", name) if "Physical" in name else name, None, 0, busy, w=.7, facts=[("Temps occupé", pct(busy)), ("Débit", UNKNOWN if rate is None else size(rate) + "/s")], bars=[("Stockage", None if busy is None else 100 * busy)])
        for place, numbers in (self.every("physical", 300, lambda: systeme.physical([d["id"] for d in self.drives]), {}) or {}).items():
            for name in numbers:
                if "io:" + name in m.index:
                    m.link("vol:" + place, "io:" + name, EXCHANGE, m.nodes[m.index["io:" + name]]["a"])
        files, busy = self.every("files", 15, self._files, []) or [], {}
        for name, n, path in files:
            m.node("f:" + name, "stock", "Base de données" if name.endswith("sqlite3") else "Journal", name, None, 1, self._rate("db:atlas") if name == "atlas.sqlite3" else None, w=.2 + .4 * scale(n, 1 << 30), facts=[("Taille", size(n))])
            busy[name] = self._writing(path)
            self.disk("f:" + name, path, m, busy[name])
        for a, b in (("db:atlas", "f:atlas.sqlite3"), ("s:index", "f:sens.sqlite3"), ("s:evolutive", "f:evolutive.sqlite3"), ("s:activite", "f:activite.log"), ("ollama", "f:ollama.log"), ("llama", "f:llama.log")):
            m.link(a, b, 7, busy.get(b[2:]))
        # Lecture et écriture des programmes. Windows donne le débit de chaque programme, pas le disque : c'est celui où sont ses fichiers.
        for ident in ("serveur", "ollama", "llama", "neuronal"):
            if ident in m.index:
                place = self.volume(self.homes.get(ident) or self.state.path)
                if place:
                    m.link(ident, place, EXCHANGE, self._flowing(ident))

    def _flowing(self, ident):
        """Débit d'un programme, de 0 à 1. Le bruit de fond d'un programme au repos vaut 0."""
        rate = self.moved.get(ident)
        return None if rate is None else 0.0 if rate < QUIET else scale(rate, 500 << 20)

    def _writing(self, path):
        """Ce fichier vient d'être modifié : le débit du serveur, sinon 0."""
        last = 0
        for p in (path, path + "-wal"):
            try:
                last = max(last, os.stat(p).st_mtime)
            except OSError:
                pass
        return max(.08, self._flowing("serveur") or 0) if time.time() - last < 4 else 0.0

    def _sample(self):
        start = time.perf_counter()
        m, self.uses, self.notes = Sketch(), [], []
        self.grains, self.pale, self.moved, self.homes = {}, set(), {}, {}
        path = BUS.path
        trace = set(path["steps"]) if time.time() - path["t"] < TRAIL else set()
        if trace - self.trace:
            self.slow.pop("base", None)                  # les fiches de cette réponse doivent être dessinées tout de suite
        self.trace = trace
        load = self.state.load.read()
        self.drives = self.every("disks", 15, systeme.disks, []) or []
        names, engines, held = self._calcul(m, load)
        self._process(m, load, names, engines, held)
        for part in (self._services, self._heart, self._work, lambda m: self._ia(m, held), self._learning, self._routes, self._memory, self._network, self._storage, self._states):
            try:
                part(m)
            except Exception as exc:                  # une partie illisible ne cache pas les autres, et l'écran le dit
                self.notes.append(f"Une partie n'a pas pu être lue ({type(exc).__name__})")
                if os.getenv("ATLAS_NEURAL_DEBUG"):
                    raise
        for a, b in self.uses:
            m.link(a, b, 6)
        m.links = {k: w for k, w in m.links.items() if k[0] in m.index and k[1] in m.index}
        # Un nuage de points qui change nettement de taille demande aussi une nouvelle place.
        sizes = tuple((k, round(4 * math.log2(1 + v[0]))) for k, v in self.grains.items())
        signature = hash((tuple((n["id"], n["n"], n["p"], n["z"], n["new"]) for n in m.nodes), tuple(m.links), sizes))
        if signature != self.signature:
            self.signature, self.version = signature, self.version + 1
        self.cost = (time.perf_counter() - start) * 1000
        self.last, self.at = m, time.monotonic()

    def _states(self, m):
        """Halo orange : attend. Halo rouge : bloqué. La raison est dans la fiche de l'élément."""
        ram = self.state.load.read()["ram"]["percent"]
        found = branches.states(self.state, self.drives, ram, (self.slow.get("evo") or (0, None))[1], ((self.slow.get("models") or (0, None))[1] or {}).get("ready"))
        found.update(self.asking)
        with BUS.lock:
            late = [r for r in list(BUS.rows)[-60:] if r["state"] == "erreur" and time.time() - r["t"] < 20]
        for r in late:
            found.setdefault(r["source"], (branches.STOP, "Le dernier échange a échoué."))
        self.halo = {k: v for k, v in found.items() if k in m.index}
        for ident, (colour, why) in self.halo.items():
            n = m.nodes[m.index[ident]]
            n["f"] = [("Bloqué" if colour == branches.STOP else "Attend", why), *n["f"]]

    # ------------------------------------------------------------------ lecture par l'écran
    def view(self, after=0, version=-1, selected="", opened="", density=""):
        """``version`` : carte que l'écran connaît déjà. ``opened`` : élément dont on veut voir l'intérieur."""
        with self.lock:
            self.looked = time.monotonic()
            if density in DENSITY and density != self.density:
                self.density = density
                self.slow.pop("base", None)
                if "networks" in self.slow:                 # relus tout de suite, sans faire disparaître ceux qu'on voit
                    self.slow["networks"] = (float("-inf"), self.slow["networks"][1])
                self.at = None
            self.open = {k: t for k, t in self.open.items() if time.monotonic() - t < WATCHED}
            if opened:
                if not self._opened(opened):
                    self.slow.pop("base", None) if opened in ("table:notes", "table:messages", "cog:memory") else None
                if len(self.open) < 20 or opened in self.open:
                    self.open[opened] = time.monotonic()
                    if opened.startswith("skill:") and self.last and opened in self.last.index:      # entrer dans une fiche ne referme pas son thème
                        self.open[self.last.nodes[self.last.index[opened]]["p"]] = time.monotonic()
            if selected.startswith("skill:"):                  # la fiche choisie reste dessinée
                self.open[selected] = time.monotonic()
            if self.at is None or time.monotonic() - self.at >= MIN:
                self._sample()
            m = self.last
            number = lambda v: -1 if v is None else round(v * 100)
            counts = {k: sum(n["s"] == k for n in m.nodes) for k in STATES}
            out = {"version": self.version, "time": time.time(), "a": [number(n["a"]) for n in m.nodes], "s": "".join(n["s"] for n in m.nodes), "w": [number(n["w"]) for n in m.nodes], "l": [number(w) for w in m.links.values()],
                   "count": BUS.count, "events": BUS.since(max(after, BUS.count - KEEP)) if after <= BUS.count else BUS.since(0), "totals": {"nodes": len(m.nodes), **counts, "unknown": sum(n["a"] is None for n in m.nodes), "memory": self.stored}, "notes": self.notes, "births": self.births, "cost": round(self.cost, 1)}
            out["resources"] = [{"id": n["id"], "name": n["n"], "state": STATES[n["s"]], "why": self.empty.get(n["id"], ""), "bars": [[k, None if v is None or n["s"] == "h" else round(v, 1)] for k, v in n["b"]]}
                                for n in m.nodes if n["id"] in ("cpu", "ram") or n["id"].startswith(("gpu:", "vram:", "dev:")) and "/" not in n["id"]]
            out["density"] = self.density
            place = lambda rows: {str(m.index[k]): v for k, v in rows.items() if k in m.index}
            out["grains"], out["halo"], out["pale"] = place(self.grains), place({k: v[0] for k, v in self.halo.items()}), [m.index[k] for k in self.pale if k in m.index]
            path, used = BUS.path, self.state.using or {}
            out["trail"] = {"n": path["n"], "steps": path["steps"], "age": round(time.time() - path["t"], 1), "over": round(time.time() - used["end"], 1) if (used.get("end") or 0) >= path["t"] else None} if self.trace else None
            if version != self.version:
                out["nodes"] = [[n["id"], n["r"], n["k"], n["n"], m.index.get(n["p"], -1), n["z"], *(n["new"] if n["new"][1] else ())] for n in m.nodes]
                out["links"] = [[m.index[a], m.index[b], k] for a, b, k in m.links]
                out["regions"], out["kinds"] = REGIONS, LINKS
            if selected in m.index:
                n = m.nodes[m.index[selected]]
                out["detail"] = {"id": n["id"], "name": n["n"], "kind": n["k"], "region": REGIONS[n["r"]], "state": STATES[n["s"]], "activity": n["a"], "facts": [[k, str(v)] for k, v in n["f"]], "bars": [[k, None if v is None else round(v, 1)] for k, v in n["b"]], "history": n["history"]}
            return out
