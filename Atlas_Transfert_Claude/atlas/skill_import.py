"""Import en masse de skills et d'agents depuis des dépôts GitHub sous licence libre.

Règles :
- seuls les dépôts listés (ou ajoutés explicitement par l'utilisateur) sont téléchargés ;
- chaque skill garde sa licence ; un fichier dont la licence n'est pas libre (MIT, Apache-2.0,
  BSD, ISC, CC0, CC-BY, CC-BY-SA, Unlicense) est ignoré ;
- seuls les fichiers texte Markdown sont extraits ; scripts et binaires ne sont ni copiés
  ni exécutés (même règle que la veille documentaire) ;
- les éléments importés arrivent désactivés, sauf ceux du pack de départ.
"""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

from .skills import parse, slug, MAX_FILE

# Dépôts vérifiés le 20/12/2026 (licence déclarée par GitHub). "default": importé sans action.
SOURCES = [
    {"repo": "anthropics/skills", "license": "par skill (Apache-2.0)", "default": True, "about": "Skills officiels d'Anthropic"},
    {"repo": "obra/superpowers", "license": "MIT", "default": True, "about": "Méthode : plan, TDD, débogage, revue, git"},
    {"repo": "obra/superpowers-skills", "license": "MIT", "default": True, "about": "Skills communautaires Superpowers"},
    {"repo": "wshobson/agents", "license": "MIT", "default": True, "about": "Grande bibliothèque d'agents et de skills"},
    {"repo": "VoltAgent/awesome-claude-code-subagents", "license": "MIT", "default": True, "about": "100+ sous-agents en 10 catégories"},
    {"repo": "alirezarezvani/claude-skills", "license": "MIT", "default": True, "about": "400+ skills par métier"},
    {"repo": "nextlevelbuilder/ui-ux-pro-max-skill", "license": "MIT", "default": True, "about": "Design UI/UX"},
    {"repo": "coreyhaines31/marketingskills", "license": "MIT", "default": True, "about": "Marketing, SEO, copywriting"},
    {"repo": "gamedev-skills/awesome-gamedev-agent-skills", "license": "Apache-2.0", "default": True, "about": "Jeu vidéo : Godot, Unity, Phaser…"},
    {"repo": "bergside/awesome-design-skills", "license": "MIT", "default": True, "about": "Styles visuels DESIGN.md"},
    {"repo": "trailofbits/skills", "license": "CC-BY-SA-4.0", "default": True, "about": "Audit de sécurité (attribution obligatoire)"},
    {"repo": "agamm/claude-code-owasp", "license": "MIT", "default": True, "about": "OWASP Top 10 2025"},
    {"repo": "UnitOneAI/SecuritySkills", "license": "MIT", "default": True, "about": "Sécurité OWASP, NIST, MITRE"},
    {"repo": "gotalab/cc-sdd", "license": "MIT", "default": True, "about": "Développement piloté par spécification"},
    {"repo": "glittercowboy/taches-cc-resources", "license": "MIT", "default": True, "about": "Méta-skills et prompts pratiques"},
    {"repo": "vijaythecoder/awesome-claude-agents", "license": "MIT", "default": True, "about": "Équipe d'agents orchestrée"},
    {"repo": "lst97/claude-code-sub-agents", "license": "MIT", "default": True, "about": "Agents full-stack"},
    {"repo": "iannuttall/claude-agents", "license": "MIT", "default": True, "about": "Agents simples et efficaces"},
    {"repo": "0xfurai/claude-code-subagents", "license": "MIT", "default": True, "about": "Un agent par technologie"},
    {"repo": "sickn33/agentic-awesome-skills", "license": "MIT", "default": False, "about": "3 800+ skills (archive d'environ 700 Mo)"},
]
REPO = re.compile(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}")
SKIP_NAMES = {"readme.md", "changelog.md", "contributing.md", "code_of_conduct.md", "license.md", "security.md",
              "claude.md", "agents.md", "gemini.md", "template.md"}
MAX_ARCHIVE = 1024 * 1024 * 1024
MAX_ITEMS_PER_SOURCE = 6000
DEFAULT = {"sources": {}, "extra": [], "auto_update": False, "interval_days": 7, "last_run": 0, "last_result": {}}

# Pack de départ activé après le premier import (les noms absents sont ignorés sans erreur).
STARTER = {
    "obra/superpowers": ["brainstorming", "writing-plans", "executing-plans", "test-driven-development",
                         "systematic-debugging", "verification-before-completion", "requesting-code-review",
                         "using-git-worktrees", "finishing-a-development-branch", "writing-skills"],
    "anthropics/skills": ["skill-creator", "frontend-design", "mcp-builder", "webapp-testing", "pdf", "docx", "xlsx", "pptx"],
    "nextlevelbuilder/ui-ux-pro-max-skill": ["ui-ux-pro-max"],
    "coreyhaines31/marketingskills": ["copywriting", "seo-audit", "cro", "marketing-psychology"],
    "agamm/claude-code-owasp": ["owasp-security"],
    "gamedev-skills/awesome-gamedev-agent-skills": ["godot-gdscript", "phaser-core", "game-loop"],
    "VoltAgent/awesome-claude-code-subagents": ["code-reviewer", "debugger", "test-automator", "security-auditor",
                                                "database-administrator", "mobile-developer", "documentation-engineer",
                                                "frontend-developer", "backend-developer", "devops-engineer",
                                                "python-pro", "typescript-pro", "game-developer", "seo-specialist",
                                                "multi-agent-coordinator"],
}


def detect_license(text):
    """Reconnaît les licences libres courantes ; renvoie None sinon."""
    t = " ".join(text[:6000].split()).lower()
    if "apache license" in t and "version 2.0" in t:
        return "Apache-2.0"
    if "permission is hereby granted, free of charge" in t:
        return "MIT"
    if "attribution-sharealike 4.0" in t or "cc-by-sa-4.0" in t or "cc by-sa 4.0" in t:
        return "CC-BY-SA-4.0"
    if "creative commons attribution 4.0" in t or "cc-by-4.0" in t:
        return "CC-BY-4.0"
    if "cc0 1.0" in t:
        return "CC0-1.0"
    if "this is free and unencumbered software released into the public domain" in t:
        return "Unlicense"
    if "redistribution and use in source and binary forms" in t:
        return "BSD"
    if "permission to use, copy, modify, and/or distribute this software" in t:
        return "ISC"
    m = re.search(r"\b(mit|apache-2\.0|bsd-[23]-clause|isc|cc0-1\.0|cc-by-4\.0|cc-by-sa-4\.0)\b", t[:200])
    if m and len(t) < 200:
        return m.group(1).upper().replace("APACHE-2.0", "Apache-2.0")
    return None


def _license_in(folder):
    for name in ("LICENSE", "LICENSE.txt", "LICENSE.md", "LICENCE", "COPYING", "license", "License.txt"):
        f = folder / name
        if f.is_file():
            try:
                return detect_license(f.read_text(encoding="utf-8", errors="replace")), f
            except OSError:
                pass
    return None, None


def _agent_like(rel, meta):
    parts = [p.lower() for p in rel.parts[:-1]]
    if not meta.get("name") or not meta.get("description"):
        return False
    if any(p in ("template", "templates", "examples", "example") for p in parts):
        return False
    return any("agent" in p for p in parts) or "tools" in meta or "model" in meta


def scan_tree(root):
    """Trouve les skills et agents dans un dépôt extrait. Ne lit que du texte."""
    root = Path(root)
    skills, agents = [], []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in (".git", ".github", "node_modules", "__pycache__", ".venv"))
        here = Path(dirpath)
        for fn in sorted(filenames):
            if not fn.lower().endswith(".md"):
                continue
            f = here / fn
            rel = f.relative_to(root)
            try:
                if f.is_symlink() or f.stat().st_size > MAX_FILE:
                    continue
                text = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            meta, body = parse(text)
            if fn == "SKILL.md":
                if meta.get("name") and meta.get("description") and body.strip():
                    skills.append((rel, meta, text))
            elif fn.lower() not in SKIP_NAMES and _agent_like(rel, meta) and body.strip():
                agents.append((rel, meta, text))
    return skills, agents


def _category(rel, meta):
    c = str(meta.get("category", "") or "")
    if c:
        return c[:60]
    ignore = {"skills", "agents", "plugins", "categories", "src", ".claude", "claude", ".cursor", ".codex", ".agents"}
    for p in reversed(rel.parts[:-2] if rel.name == "SKILL.md" else rel.parts[:-1]):
        if p.lower() not in ignore:
            return re.sub(r"^\d+-", "", p)[:60]
    return ""


def _file_list(root):
    """Liste de tous les fichiers du dépôt d'origine (même ceux non extraits)."""
    manifest = Path(root) / ".atlas_files.txt"
    if manifest.is_file():
        return [PurePosixPath(l) for l in manifest.read_text(encoding="utf-8").splitlines() if l]
    return [PurePosixPath(p.relative_to(root).as_posix()) for p in Path(root).rglob("*") if p.is_file()]


SCRIPT_EXT = (".py", ".js", ".mjs", ".cjs", ".ts", ".sh", ".ps1", ".bat", ".cmd", ".rb", ".pl", ".exe")


def _has_scripts(root, rel_dir, files):
    if not rel_dir.parts:
        return any(f.suffix.lower() in SCRIPT_EXT for f in files)
    prefix = PurePosixPath(*rel_dir.parts)
    return any(f.suffix.lower() in SCRIPT_EXT and prefix in f.parents for f in files)


def _copy_references(folder, out):
    """Copie les fichiers Markdown annexes d'un skill (références), jamais un skill imbriqué."""
    nested = {d for d in folder.rglob("SKILL.md") if d.parent != folder}
    nested_dirs = [d.parent for d in nested]
    for extra in folder.rglob("*.md"):
        if extra.name == "SKILL.md" and extra.parent == folder or extra.is_symlink():
            continue
        if any(n == extra.parent or n in extra.parents for n in nested_dirs):
            continue
        r = extra.relative_to(folder)
        if len(r.parts) > 4 or extra.stat().st_size > MAX_FILE:
            continue
        dst = out / r
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(extra, dst)


def install_tree(root, repo, dest_skills, dest_agents, repo_license=None, seen=None):
    """Copie les skills et agents trouvés dans ``_bibliotheque/<source>``.

    Renvoie un résumé. ``seen`` contient les empreintes déjà importées (déduplication entre sources).
    """
    root = Path(root)
    seen = set() if seen is None else seen
    lic, _ = _license_in(root)
    lic = lic or repo_license
    sid = slug(repo.replace("/", "--"))
    url = f"https://github.com/{repo}"
    result = {"repo": repo, "skills": 0, "agents": 0, "duplicates": 0, "refused_license": 0, "license": lic or "inconnue"}
    skills, agents = scan_tree(root)
    files = _file_list(root)
    staging = {k: Path(tempfile.mkdtemp(prefix="atlas-import-")) for k in ("skill", "agent")}
    entries = {"skill": {}, "agent": {}}
    try:
        for kind, rows in (("skill", skills), ("agent", agents)):
            for rel, meta, text in rows[:MAX_ITEMS_PER_SOURCE]:
                folder = root / rel.parent
                own, _ = _license_in(folder) if kind == "skill" else (None, None)
                declared = str(meta.get("license", "")).strip()
                if kind == "skill" and own is None and declared and declared.lower().startswith(("proprietary", "all rights")):
                    result["refused_license"] += 1
                    continue
                item_lic = own or lic
                if not item_lic:
                    result["refused_license"] += 1
                    continue
                digest = hashlib.sha256(" ".join(text.split()).encode("utf-8")).hexdigest()
                if digest in seen:
                    result["duplicates"] += 1
                    continue
                name = slug(meta.get("name")) or slug(rel.parent.name if kind == "skill" else rel.stem)
                if not name:
                    continue
                key, n = name, 2
                while key in entries[kind]:
                    key, n = f"{name}-{n}", n + 1
                seen.add(digest)
                scripts = kind == "skill" and _has_scripts(root, rel.parent, files)
                if kind == "skill":
                    out = staging[kind] / key
                    out.mkdir()
                    (out / "SKILL.md").write_text(text, encoding="utf-8")
                    if rel.parent.parts:
                        _copy_references(folder, out)
                    if own:
                        lf = _license_in(folder)[1]
                        shutil.copyfile(lf, out / "LICENSE.txt")
                else:
                    (staging[kind] / f"{key}.md").write_text(text, encoding="utf-8")
                entries[kind][key] = {"license": item_lic, "url": f"{url}/blob/HEAD/{rel.as_posix()}",
                                      "scripts": scripts, "category": _category(rel, meta)}
                result["skills" if kind == "skill" else "agents"] += 1
        repo_lic_file = _license_in(root)[1]
        for kind, dest in (("skill", Path(dest_skills)), ("agent", Path(dest_agents))):
            target = dest / "_bibliotheque" / sid
            if not entries[kind]:
                if target.exists():
                    shutil.rmtree(target)
                continue
            if repo_lic_file:
                shutil.copyfile(repo_lic_file, staging[kind] / "LICENSE.txt")
            info = {"repo": repo, "url": url, "license": lic or "par fichier", "imported": int(time.time()),
                    "entries": entries[kind]}
            (staging[kind] / "SOURCE.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
            target.parent.mkdir(parents=True, exist_ok=True)
            old = target.with_name(target.name + ".ancien")
            if old.exists():
                shutil.rmtree(old)
            if target.exists():
                target.rename(old)
            shutil.move(str(staging[kind]), str(target))
            if old.exists():
                shutil.rmtree(old)
    finally:
        for p in staging.values():
            shutil.rmtree(p, ignore_errors=True)
    return result


def _safe_extract_md(data, dest):
    """Extrait uniquement les .md et fichiers LICENSE d'une archive, sans chemin dangereux."""
    listing = []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in z.infolist():
            name = PurePosixPath(info.filename)
            if info.is_dir() or len(name.parts) < 2 or any(p in ("..", "") for p in name.parts) or name.is_absolute():
                continue
            listing.append("/".join(name.parts[1:]))
            base = name.name.lower()
            if not (base.endswith(".md") or base.startswith(("license", "licence", "copying"))):
                continue
            if info.file_size > MAX_FILE or (info.external_attr >> 16) & 0o170000 == 0o120000:
                continue
            out = Path(dest).joinpath(*name.parts[1:])
            out.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(out, "wb") as dst:
                shutil.copyfileobj(src, dst)
    Path(dest).mkdir(parents=True, exist_ok=True)
    (Path(dest) / ".atlas_files.txt").write_text("\n".join(listing), encoding="utf-8")


def fetch(repo, dest, timeout=120):
    """Télécharge l'archive ZIP de la branche par défaut (codeload.github.com), git en secours."""
    if not REPO.fullmatch(repo):
        raise ValueError("Dépôt invalide, format attendu : propriétaire/nom.")
    url = f"https://codeload.github.com/{repo}/zip/HEAD"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Atlas-IA-Local"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read(MAX_ARCHIVE + 1)
        if len(data) > MAX_ARCHIVE:
            raise ValueError("Archive trop volumineuse.")
        _safe_extract_md(data, dest)
        return "zip"
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        git = shutil.which("git")
        if not git:
            raise RuntimeError(f"Téléchargement impossible : {exc}")
        tmp = Path(dest).with_name(Path(dest).name + "-git")
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
        # Pas de hooks ni de sous-modules : un clone superficiel en lecture seule.
        hooks = tempfile.mkdtemp(prefix="atlas-nohooks-")
        subprocess.run([git, "-c", f"core.hooksPath={hooks}", "clone", "--depth", "1", "--no-recurse-submodules", "--quiet",
                        f"https://github.com/{repo}.git", str(tmp)], check=True, timeout=600, env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        listing = []
        for f in tmp.rglob("*"):
            if f.is_file() and ".git" not in f.parts:
                listing.append(f.relative_to(tmp).as_posix())
            if f.is_file() and not f.is_symlink() and ".git" not in f.parts and (f.suffix.lower() == ".md" or f.name.lower().startswith(("license", "licence", "copying"))):
                out = Path(dest) / f.relative_to(tmp)
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, out)
        Path(dest).mkdir(parents=True, exist_ok=True)
        (Path(dest) / ".atlas_files.txt").write_text("\n".join(listing), encoding="utf-8")
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.rmtree(hooks, ignore_errors=True)
        return "git"


class Importer:
    def __init__(self, path, library):
        self.path = Path(path)
        self.library = library
        self.config_path = self.path / "skills_import.json"
        self.lock = threading.RLock()
        self.running = False
        self.message = "Aucun import en cours."
        self.stop_event = threading.Event()
        self.halted = lambda: False            # v0.68.0 : « Tout arrêter », branché par le serveur
        self.config = json.loads(json.dumps(DEFAULT))
        try:
            self.config.update(json.loads(self.config_path.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            pass
        self.thread = threading.Thread(target=self._scheduler, daemon=True)
        self.thread.start()

    def _save(self):
        tmp = self.config_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.config, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.config_path)

    def sources(self):
        rows = []
        for s in SOURCES + [dict(e, extra=True) for e in self.config.get("extra", [])]:
            row = dict(s)
            row["enabled"] = bool(self.config["sources"].get(s["repo"], s.get("default", True)))
            row["result"] = self.config.get("last_result", {}).get(s["repo"])
            rows.append(row)
        return rows

    def status(self):
        return {"running": self.running, "message": self.message, "auto_update": self.config["auto_update"],
                "interval_days": self.config["interval_days"], "last_run": self.config["last_run"],
                "sources": self.sources()}

    def configure(self, data):
        with self.lock:
            if "auto_update" in data:
                self.config["auto_update"] = bool(data["auto_update"])
            if "interval_days" in data:
                d = int(data["interval_days"])
                if not 1 <= d <= 90:
                    raise ValueError("Intervalle entre 1 et 90 jours.")
                self.config["interval_days"] = d
            if isinstance(data.get("sources"), dict):
                known = {s["repo"] for s in self.sources()}
                for repo, on in data["sources"].items():
                    if repo in known:
                        self.config["sources"][repo] = bool(on)
            if data.get("add"):
                repo = str(data["add"]).strip().removeprefix("https://github.com/").strip("/")
                if not REPO.fullmatch(repo):
                    raise ValueError("Dépôt invalide, format attendu : propriétaire/nom.")
                if repo in {s["repo"] for s in self.sources()}:
                    raise ValueError("Ce dépôt est déjà dans la liste.")
                if len(self.config["extra"]) >= 100:
                    raise ValueError("100 dépôts ajoutés maximum.")
                self.config["extra"].append({"repo": repo, "license": "détectée à l'import", "default": True, "about": "Ajouté par toi"})
            if data.get("remove"):
                self.config["extra"] = [e for e in self.config["extra"] if e["repo"] != data["remove"]]
            self._save()
            return self.status()

    def trigger(self, repos=None):
        with self.lock:
            if self.running:
                raise ValueError("Un import est déjà en cours.")
            todo = [s for s in self.sources() if s["enabled"] and (not repos or s["repo"] in repos)]
            if not todo:
                raise ValueError("Aucune source activée.")
            self.running = True
            self.message = "Préparation de l'import…"
        threading.Thread(target=self._run, args=(todo,), daemon=True).start()
        return {"started": True, "sources": len(todo)}

    def _run(self, todo):
        seen, results = set(), {}
        try:
            for i, s in enumerate(todo, 1):
                if self.stop_event.is_set():
                    break
                self.message = f"Import {i}/{len(todo)} : {s['repo']}…"
                work = Path(tempfile.mkdtemp(prefix="atlas-src-"))
                try:
                    fetch(s["repo"], work / "repo")
                    lic = None if s.get("extra") or s["license"].startswith("par ") else s["license"]
                    results[s["repo"]] = install_tree(work / "repo", s["repo"], self.library.dirs["skill"],
                                                      self.library.dirs["agent"], lic, seen)
                except Exception as exc:  # une source en erreur n'arrête pas les autres
                    results[s["repo"]] = {"repo": s["repo"], "error": str(exc)[:300]}
                finally:
                    shutil.rmtree(work, ignore_errors=True)
            self.library.reload()
            starter = [f"lib:{kind}:{slug(repo.replace('/', '--'))}/{name}"
                       for repo, names in STARTER.items() for name in names for kind in ("skill", "agent")]
            activated = self.library.enable_many(starter, "starter-v1")
            with self.lock:
                self.config["last_run"] = int(time.time())
                self.config.setdefault("last_result", {}).update(results)
                self._save()
            sk = sum(r.get("skills", 0) for r in results.values())
            ag = sum(r.get("agents", 0) for r in results.values())
            err = sum(1 for r in results.values() if "error" in r)
            self.message = f"Import terminé : {sk} skills et {ag} agents importés" + (f", {activated} activés (pack de départ)" if activated else "") + (f", {err} source(s) en erreur." if err else ".")
        finally:
            self.running = False

    def _scheduler(self):
        while not self.stop_event.wait(600):
            c = self.config
            if not self.halted() and c["auto_update"] and not self.running and time.time() - c["last_run"] > c["interval_days"] * 86400:
                try:
                    self.trigger()
                except ValueError:
                    pass

    def close(self):
        self.stop_event.set()
