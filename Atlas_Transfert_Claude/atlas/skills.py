"""Bibliothèque de skills et d'agents au format Markdown standard.

Un skill est un dossier ``skills/<nom>/SKILL.md`` ; un agent est un fichier ``agents/<nom>.md``.
Chaque fichier commence par un en-tête ``---`` contenant au minimum ``name`` et ``description``,
puis les instructions en Markdown. Ce format est celui des dépôts publics (Agent Skills,
sous-agents Claude Code), ce qui permet d'en ajouter par simple copie de dossier.

Trois origines :
- ``builtin`` : pack fourni avec Atlas (``atlas/bibliotheque``), lecture seule ;
- ``user``    : créés ou copiés par l'utilisateur dans le dossier de données, modifiables ;
- ``lib``     : importés depuis GitHub par ``skill_import`` (``_bibliotheque/<source>/``).

Ce module ne fait que lire et écrire du texte : aucun script n'est jamais exécuté.
"""
import json
import hashlib
import os
import re
import shutil
import threading
import time
import unicodedata
from pathlib import Path

BUILTIN = Path(__file__).parent / "bibliotheque"
KINDS = ("skill", "agent")
NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
MAX_FILE = 256 * 1024
MAX_DESCRIPTION = 1024
FILTERS = ("all", "enabled", "builtin", "user", "lib")
VERDICTS = ("conseillee", "verifier", "deconseillee")      # v0.73.0 : avis donnés par la relecture (relecture.py)


def slug(value):
    """Nom de fichier sûr, au format des skills publics (minuscules, tirets)."""
    s = re.sub(r"[^a-z0-9_-]+", "-", str(value).strip().lower()).strip("-_")
    return s[:64]


def _scalar(value):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        inner = value[1:-1]
        return inner.replace('\\"', '"') if value[0] == '"' else inner.replace("''", "'")
    if value.startswith("[") and value.endswith("]"):
        return [_scalar(v) for v in value[1:-1].split(",") if v.strip()]
    return value


def parse(text):
    """Découpe un fichier Markdown en (en-tête, corps).

    Analyseur volontairement réduit au sous-ensemble YAML utilisé par les skills :
    ``clé: valeur``, chaînes entre guillemets, listes ``[a, b]`` ou ``- a``, blocs ``|`` et ``>``.
    Retourne ({}, texte) si l'en-tête est absent.
    """
    text = text.lstrip("\ufeff")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return {}, text
    meta, key, block, folded = {}, None, None, False
    for raw in lines[1:end]:
        if block is not None:
            if raw.startswith((" ", "\t")) or not raw.strip():
                block.append(raw.strip())
                meta[key] = (" " if folded else "\n").join(block).strip()
                continue
            block = None
        if raw.startswith((" ", "\t")) and key:
            item = raw.strip()
            if item.startswith("- "):
                if not isinstance(meta.get(key), list):
                    meta[key] = []
                meta[key].append(_scalar(item[2:]))
            elif isinstance(meta.get(key), str):
                meta[key] = (meta[key] + " " + item).strip()
            continue
        m = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", raw)
        if not m:
            continue
        key, value = m.group(1).lower(), m.group(2)
        if value.strip() in ("|", ">", "|-", ">-", "|+", ">+"):
            block, folded = [], value.strip().startswith(">")
            meta[key] = ""
        else:
            meta[key] = _scalar(value) if value.strip() else ""
    return meta, "\n".join(lines[end + 1:]).lstrip("\n")


def render(meta, body):
    """Écrit un fichier au format standard. Les valeurs sont sur une ligne et entre guillemets."""
    out = ["---"]
    for k, v in meta.items():
        if v in (None, "", []):
            continue
        if isinstance(v, list):
            v = ", ".join(str(x) for x in v)
        v = " ".join(str(v).split()).replace("\\", "\\\\").replace('"', '\\"')
        out.append(f'{k}: "{v}"')
    out.append("---")
    return "\n".join(out) + "\n\n" + body.strip() + "\n"


def validate(kind, name, description, body):
    if kind not in KINDS:
        raise ValueError("Type inconnu : skill ou agent.")
    name = slug("".join(c for c in unicodedata.normalize("NFD", str(name)) if not unicodedata.combining(c)))   # « Relecture vérifiée » → relecture-verifiee
    if not NAME.fullmatch(name or ""):
        raise ValueError("Nom invalide : lettres minuscules, chiffres et tirets, 64 caractères maximum.")
    description = " ".join(str(description).split())
    if not 10 <= len(description) <= MAX_DESCRIPTION:
        raise ValueError("Description obligatoire, entre 10 et 1024 caractères : elle sert à choisir le bon skill.")
    body = str(body).replace("\r\n", "\n").strip()
    if not body:
        raise ValueError("Instructions vides.")
    if len(body.encode("utf-8")) > MAX_FILE:
        raise ValueError("Instructions limitées à 256 Kio.")
    return name, description, body


class Library:
    """Index en mémoire des skills et agents, rechargé après chaque modification."""

    def __init__(self, path, builtin=BUILTIN):
        self.path = Path(path)
        self.builtin = Path(builtin)
        self.dirs = {"skill": self.path / "skills", "agent": self.path / "agents"}
        for d in self.dirs.values():
            d.mkdir(parents=True, exist_ok=True)
        self.trash = self.path / "skills_corbeille"
        self.state_path = self.path / "skills_state.json"
        self.lock = threading.RLock()
        self.items = None
        self.review = lambda item: None            # v0.73.0 : avis de la relecture, branché par relecture.Reviewer
        self.undo, self.on_change = None, None      # v0.70.0 : dernier geste groupé ; l'index se met à jour
        self.state = {"enabled": {}, "starter_applied": [], "recus": {}}
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
            if isinstance(data.get("enabled"), dict):
                self.state["enabled"] = {str(k): bool(v) for k, v in data["enabled"].items()}
            if isinstance(data.get("recus"), dict):
                self.state["recus"] = {str(k): str(v)[:40] for k, v in data["recus"].items()}
            if isinstance(data.get("starter_applied"), list):
                self.state["starter_applied"] = [str(x) for x in data["starter_applied"]]
        except (OSError, ValueError, TypeError, AttributeError):
            pass

    # ----- lecture -----
    def _save_state(self):
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.state_path)

    def _read(self, kind, origin, file, ident, extra=None):
        try:
            if file.stat().st_size > MAX_FILE:
                return None
            text = file.read_text(encoding="utf-8", errors="replace")
            meta, body = parse(text)
        except OSError:
            return None
        name, description = str(meta.get("name", "")).strip(), " ".join(str(meta.get("description", "")).split())
        if not name or not description:
            return None
        item = {"id": ident, "kind": kind, "origin": origin, "name": name[:100],
                "description": description[:MAX_DESCRIPTION], "file": str(file),
                "category": str(meta.get("category", "") or meta.get("categorie", ""))[:60],
                "tools": meta.get("tools", ""), "source": "Atlas" if origin == "builtin" else "Moi",
                "license": "Atlas" if origin == "builtin" else "Personnel", "url": "",
                "scripts": False, "size": len(body),
                "mark": hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:20]}      # change avec le texte ; pareil pour deux copies
        if isinstance(item["tools"], list):
            item["tools"] = ", ".join(map(str, item["tools"]))
        item["tools"] = str(item["tools"])[:200]
        if kind == "agent":
            # v0.39.0 : skills de l'agent, IA préférée et droits maximum. Sans la ligne « droits », l'agent ne limite rien.
            item["skills"], item["ia"] = self.words(meta.get("skills", ""))[:6], str(meta.get("ia", ""))[:200]
            item["droits"] = [w for w in self.words(meta["droits"]) if w != "aucun"] if "droits" in meta else None
        if extra:
            item.update(extra)
        return item

    @staticmethod
    def words(value):
        """Liste écrite « a, b » ou « [a, b] » dans l'en-tête d'une fiche."""
        return [w for w in (str(x).strip()[:200] for x in (value if isinstance(value, list) else str(value or "").split(","))) if w]

    def linked(self, agent):
        """Skills rattachés à un agent, avec leur texte. Un skill éteint n'est jamais utilisé."""
        out, rows = [], sorted(self._all().values(), key=lambda i: ("user", "builtin", "lib").index(i["origin"]))
        for ref in agent.get("skills") or []:
            it = next((i for i in rows if i["kind"] == "skill" and self.enabled(i) and (i["id"] == ref or i["name"] == ref)), None)
            if it and it["id"] not in {o["id"] for o in out}:
                out.append(self.get(it["id"]))
        return out

    def _scan_origin(self, root, origin, prefix):
        found = []
        sroot, aroot = root / "skills", root / "agents"
        if origin == "user":
            sroot, aroot = self.dirs["skill"], self.dirs["agent"]
        if sroot.is_dir():
            for d in sorted(sroot.iterdir()):
                if d.is_dir() and not d.name.startswith(("_", ".")) and (d / "SKILL.md").is_file():
                    it = self._read("skill", origin, d / "SKILL.md", f"{prefix}:skill:{d.name}")
                    if it:
                        found.append(it)
        if aroot.is_dir():
            for f in sorted(aroot.glob("*.md")):
                it = self._read("agent", origin, f, f"{prefix}:agent:{f.stem}")
                if it:
                    found.append(it)
        return found

    def _scan_lib(self):
        found = []
        for kind in KINDS:
            base = self.dirs[kind] / "_bibliotheque"
            if not base.is_dir():
                continue
            for src in sorted(p for p in base.iterdir() if p.is_dir()):
                try:
                    info = json.loads((src / "SOURCE.json").read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    info = {}
                entries = info.get("entries", {}) if isinstance(info.get("entries"), dict) else {}
                files = sorted(src.glob("*/SKILL.md")) if kind == "skill" else sorted(src.glob("*.md"))
                for f in files:
                    key = f.parent.name if kind == "skill" else f.stem
                    e = entries.get(key, {})
                    extra = {"source": info.get("repo", src.name), "url": e.get("url", info.get("url", "")),
                             "license": e.get("license", info.get("license", "?")), "scripts": bool(e.get("scripts")),
                             "category": e.get("category", "")}
                    it = self._read(kind, "lib", f, f"lib:{kind}:{src.name}/{key}", extra)
                    if it:
                        found.append(it)
        return found

    def reload(self):
        with self.lock:
            items = self._scan_origin(self.builtin, "builtin", "builtin") + self._scan_origin(self.path, "user", "user") + self._scan_lib()
            first, self.items = self.items is None, {it["id"]: it for it in items}
            if not first:
                self._changed()
            return len(self.items)

    def _all(self):
        with self.lock:
            if self.items is None:
                self.reload()
            return self.items

    def enabled(self, item):
        """Par défaut : pack intégré et créations personnelles activés, imports désactivés."""
        v = self.state["enabled"].get(item["id"])
        return item["origin"] != "lib" if v is None else v

    def public(self, item):
        out = {k: v for k, v in item.items() if k not in ("file", "mark")}
        out["relecture"] = self.review(item)
        out["enabled"] = self.enabled(item)
        if item["id"] in self.state["recus"]:
            out["source"] = "Reçu de " + self.state["recus"][item["id"]]
        out["editable"] = item["origin"] == "user"
        return out

    def counts(self):
        items = self._all().values()
        c = {k: {"total": 0, "enabled": 0, "builtin": 0, "user": 0, "lib": 0} for k in KINDS}
        for it in items:
            row = c[it["kind"]]
            row["total"] += 1
            row[it["origin"]] += 1
            row["enabled"] += self.enabled(it)
        return c

    def _matching(self, kind, query, filter, avis=""):
        """Fiches de l'onglet qui répondent à la recherche, au filtre et à l'avis de la relecture, dans l'ordre d'affichage."""
        if kind not in KINDS:
            raise ValueError("Type inconnu.")
        if filter not in FILTERS:
            raise ValueError("Filtre inconnu.")
        if avis not in ("", "aucun", *VERDICTS):
            raise ValueError("Avis inconnu.")
        words = [w for w in str(query).lower().split() if w][:8]
        rows = []
        for it in self._all().values():
            if it["kind"] != kind:
                continue
            if filter == "enabled" and not self.enabled(it):
                continue
            if filter in ("builtin", "user", "lib") and it["origin"] != filter:
                continue
            if avis and (self.review(it) or {}).get("avis", "aucun") != avis:
                continue
            if words:
                hay = " ".join((it["name"], it["description"], it["category"], it["source"])).lower()
                if not all(w in hay for w in words):
                    continue
                score = sum(3 if w in it["name"].lower() else 1 for w in words)
            else:
                score = 0
            rows.append((-score, {"builtin": 0, "user": 1, "lib": 2}[it["origin"]], it["name"].lower(), it))
        rows.sort(key=lambda r: r[:3])
        return [r[3] for r in rows]

    def list(self, kind="skill", query="", filter="all", offset=0, limit=50, avis=""):
        every = self._matching(kind, query, filter)
        votes = {v: {"total": 0, "enabled": 0} for v in ("aucun", *VERDICTS)}       # sur la recherche et le filtre, quel que soit l'avis choisi
        rows = []
        for i in every:
            mine = (self.review(i) or {}).get("avis", "aucun")
            votes[mine]["total"] += 1
            votes[mine]["enabled"] += self.enabled(i)
            if avis in ("", mine):
                rows.append(i)
        if avis not in ("", *votes):
            raise ValueError("Avis inconnu.")
        offset, limit = max(0, int(offset)), max(1, min(200, int(limit)))
        return {"total": len(rows), "on": sum(map(self.enabled, rows)), "offset": offset, "items": [self.public(i) for i in rows[offset:offset + limit]],
                "counts": self.counts(), "avis": votes, "undo": self.undo["count"] if self.undo else 0}

    def set_many(self, kind, query, filter, value, confirm=False, avis=""):
        """« Tout sélectionner » ou « Tout désélectionner » : toute la liste filtrée, pas seulement la page visible.

        Allumer des fiches importées, que personne n'a relues, demande un accord. Rien n'est lancé : une fiche allumée peut seulement être choisie."""
        with self.lock:
            rows = [i for i in self._matching(kind, query, filter, avis) if self.enabled(i) != bool(value)]
            foreign = sum(i["origin"] == "lib" for i in rows)
            if value and foreign and not confirm:
                return {"confirm": True, "count": len(rows), "imported": foreign}
            if rows:
                before = {i["id"]: self.state["enabled"].get(i["id"]) for i in rows}
                for i in rows:
                    self.state["enabled"][i["id"]] = bool(value)
                self._save_state()
                self.undo = {"count": len(rows), "before": before}
                self._changed()
            return {"changed": len(rows)}

    def undo_many(self):
        """Remet chaque fiche du dernier geste groupé comme elle était, choix manuels compris."""
        with self.lock:
            if not self.undo:
                raise ValueError("Rien à annuler.")
            before, self.undo = self.undo["before"], None
            for ident, v in before.items():
                if v is None:
                    self.state["enabled"].pop(ident, None)
                else:
                    self.state["enabled"][ident] = v
            self._save_state()
            self._changed()
            return {"changed": len(before)}

    def _changed(self):
        if self.on_change:
            self.on_change()

    def get(self, ident):
        it = self._all().get(str(ident))
        if not it:
            raise ValueError("Skill ou agent introuvable.")
        text = Path(it["file"]).read_text(encoding="utf-8", errors="replace")
        meta, body = parse(text)
        return {**self.public(it), "body": body, "text": text}

    def active(self, kind=None):
        """Éléments activés, pour la sélection automatique (lot suivant) et l'export."""
        return [self.public(it) for it in self._all().values() if self.enabled(it) and (kind is None or it["kind"] == kind)]

    # ----- écriture -----
    def import_directory(self, directory, kind="both"):
        """Importer uniquement des fiches Markdown, sans écrasement ni activation.
        Les dossiers et liens cachés sont ignorés (y compris les jonctions Windows).
        """
        from .mesdonnees import is_link
        from .vault import atomic_file
        root = Path(str(directory).strip())
        if kind not in ("both", *KINDS) or not root.is_absolute() or not root.is_dir() or is_link(root):
            raise ValueError("Choisis un dossier local existant et le type de fiches.")
        real = root.resolve()
        if any(real == d.resolve() or real.is_relative_to(d.resolve()) or d.resolve().is_relative_to(real) for d in self.dirs.values()):
            raise ValueError("Choisis un dossier distinct de la bibliothèque d'Atlas.")
        tag = "local-" + hashlib.sha256(os.fsencode(str(real))).hexdigest()[:16]
        imported, unchanged, ignored, visited = 0, 0, 0, 0
        candidates = []
        for folder, dirs, names in os.walk(real):
            folder = Path(folder)
            depth = len(folder.relative_to(real).parts)
            dirs[:] = [d for d in dirs if depth < 6 and not d.startswith((".", "_")) and not is_link(folder / d)]
            has_skill = "SKILL.md" in names
            # Le contenu d'un skill est ignoré ; ses fichiers annexes ne sont pas importés.
            if has_skill:
                dirs[:] = []
            for name in sorted(names):
                visited += 1
                if visited > 10000:
                    raise ValueError("Dossier trop vaste : choisis un dossier réservé aux skills et agents.")
                flavor = "skill" if name == "SKILL.md" else "agent" if name.lower().endswith(".md") and not has_skill else ""
                if not flavor or kind not in ("both", flavor):
                    continue
                path = folder / name
                if is_link(path) or not path.is_file() or path.stat().st_size > MAX_FILE:
                    ignored += 1
                    continue
                try:
                    raw = path.read_bytes()
                    if len(raw) > MAX_FILE:
                        raise ValueError()
                    text = raw.decode("utf-8-sig")
                    meta, body = parse(text)
                    name, _, _ = validate(flavor, meta.get("name",""), meta.get("description",""),body)
                except (UnicodeError, ValueError, OSError):
                    ignored += 1
                    continue
                candidates.append((flavor,name,raw))
                if len(candidates) > 500:
                    raise ValueError("500 fiches par import : divise ce dossier en plusieurs lots.")
        with self.lock:
            for flavor, name, raw in candidates:
                base = self.dirs[flavor] / "_bibliotheque" / tag
                key = name[:47] + "-" + hashlib.sha256(raw).hexdigest()[:16]
                target = base / key / "SKILL.md" if flavor == "skill" else base / (key + ".md")
                if any(is_link(p) for p in (target,target.parent,base,base.parent,self.dirs[flavor])):
                    raise ValueError("Import refusé : bibliothèque redirigée.")
                if target.is_file():
                    if target.read_bytes() != raw:
                        raise ValueError("Collision de fiche : aucune fiche existante n'a été remplacée.")
                    unchanged += 1
                    continue
                base.mkdir(parents=True,exist_ok=True)
                info = base / "SOURCE.json"
                if not info.exists():
                    atomic_file(info,json.dumps({"repo":"Dossier local : "+real.name,"license":"Locale, à vérifier"},ensure_ascii=False).encode())
                atomic_file(target,raw)
                imported += 1
            self.reload()
        return {"imported":imported,"unchanged":unchanged,"ignored":ignored}

    def set_enabled(self, ident, value):
        with self.lock:
            it = self._all().get(str(ident))
            if not it:
                raise ValueError("Skill ou agent introuvable.")
            self.state["enabled"][it["id"]] = bool(value)
            self._save_state()
            self._changed()
            return self.public(it)

    def received(self, ident, who):
        """v0.75.0 : cette fiche vient d'un autre PC relié."""
        with self.lock:
            self.state["recus"][str(ident)] = str(who)[:40]
            self._save_state()

    def enable_many(self, idents, tag):
        """Active une liste (pack de départ) une seule fois, sans écraser les choix manuels."""
        with self.lock:
            if tag in self.state["starter_applied"]:
                return 0
            items, n = self._all(), 0
            for ident in idents:
                if ident in items and ident not in self.state["enabled"]:
                    self.state["enabled"][ident] = True
                    n += 1
            self.state["starter_applied"].append(tag)
            self._save_state()
            return n

    def _target(self, kind, name):
        return self.dirs["skill"] / name / "SKILL.md" if kind == "skill" else self.dirs["agent"] / f"{name}.md"

    def save(self, data, overwrite=False):
        """Crée ou modifie un skill/agent personnel. Le fichier reste éditable à la main."""
        kind = str(data.get("kind", "skill"))
        name, description, body = validate(kind, data.get("name", ""), data.get("description", ""), data.get("body", ""))
        meta = {"name": name, "description": description}
        for k in ("category", "tools"):
            v = " ".join(str(data.get(k, "")).split())[:200]
            if v:
                meta[k] = v
        if kind == "agent":
            from .agent_outils import GROUPS
            meta["skills"] = self.words(data.get("skills"))[:6]
            meta["ia"] = " ".join(str(data.get("ia") or "").split())[:200]
            if data.get("droits") is not None:
                meta["droits"] = [g for g in GROUPS if g in self.words(data["droits"])] or "aucun"
        target = self._target(kind, name)
        with self.lock:
            if target.exists() and not overwrite:
                raise ValueError("Ce nom existe déjà dans tes créations. Choisis un autre nom ou modifie l'existant.")
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                self._backup(target, kind, name)
            target.write_text(render(meta, body), encoding="utf-8")
            self.reload()
            return self.public(self.items[f"user:{kind}:{name}"])

    def copy(self, ident, name=None):
        """Copie un skill intégré ou importé dans les créations personnelles pour le modifier."""
        src = self.get(ident)
        new = slug(name or src["name"])
        data = {"kind": src["kind"], "name": new, "description": src["description"], "body": src["body"],
                "category": src.get("category", ""), "tools": src.get("tools", ""),
                **{k: src.get(k) for k in ("skills", "ia", "droits")}}
        if src["origin"] == "lib":
            data["body"] = src["body"] + f"\n\n<!-- Copié depuis {src['source']} ({src['license']}) {src['url']} -->"
        if src["origin"] == "lib" and src.get("scripts"):
            # Les fichiers annexes d'un skill importé ne sont jamais copiés ici.
            data["body"] += "\n<!-- Les scripts d'origine n'ont pas été importés. -->"
        item = self.save(data)
        self.set_enabled(src["id"], False)
        return item

    def _backup(self, target, kind, name):
        dest = self.trash / time.strftime("%Y%m%d-%H%M%S") / kind
        dest.mkdir(parents=True, exist_ok=True)
        if kind == "skill":
            shutil.copytree(target.parent, dest / name, dirs_exist_ok=True)
        else:
            shutil.copy2(target, dest / target.name)
        return dest / (name if kind == "skill" else target.name)

    def delete(self, ident):
        """Seules les créations personnelles se suppriment ; elles partent dans la corbeille."""
        with self.lock:
            it = self._all().get(str(ident))
            if not it:
                raise ValueError("Skill ou agent introuvable.")
            if it["origin"] != "user":
                raise ValueError("Les skills intégrés ou importés ne se suppriment pas : désactive-les.")
            name = Path(it["file"]).parent.name if it["kind"] == "skill" else Path(it["file"]).stem
            target = self._target(it["kind"], name)
            copy = self._backup(target, it["kind"], name)
            if it["kind"] == "skill":
                shutil.rmtree(target.parent)
            else:
                target.unlink()
            self.state["enabled"].pop(it["id"], None)
            self.state["recus"].pop(it["id"], None)
            self._save_state()
            self.reload()
            return {"ok": True, "corbeille": str(self.trash), "copie": str(copy)}
