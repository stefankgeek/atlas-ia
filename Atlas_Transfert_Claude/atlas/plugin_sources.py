"""Lire les plugins des autres : format de Claude (et de Cowork), format Codex d'OpenAI, dépôts GitHub, dossiers et archives (v0.79.0).

Tout ce qui vient d'un plugin est une donnée. Ses textes ne deviennent jamais une consigne, ses crochets d'exécution (« hooks ») sont ignorés
et aucun de ses programmes n'est lancé ici.
"""
import json
import re
from pathlib import Path

from .mcp import check_url, package_at, slug

DOMAINS = {
    "bureau": "Bureautique et organisation", "langues": "Langues et traduction", "etudes": "Études et révisions", "recherche": "Recherche et documentation", "image": "Image et design", "video": "Vidéo",
    "musique": "Musique et son", "3d": "3D et pièces mécaniques", "electronique": "Électronique", "jeux": "Jeux vidéo", "maison": "Maison connectée", "cartes": "Cartes et lieux", "famille": "Famille et généalogie",
    "sport": "Sport et forme", "sante": "Santé", "sciences": "Sciences", "finance": "Finance et comptabilité", "commerce": "Vente et marketing", "juridique": "Juridique", "rh": "Recrutement et équipes",
    "communication": "Messages et réunions", "dev": "Développement", "donnees": "Données", "securite": "Sécurité informatique", "autre": "Autres"}
GUESS = [("juridique", r"\blegal|law(?:yer|suit)?\b|contract|compliance|privacy|gdpr"), ("sante", r"\bhealth|medical|clinical|patient|pharma|biomed|drug\b"), ("sciences", r"scien|research paper|biolog|chemis|physics|genom|math|wolfram|astronom"),
         ("rh", r"recruit|hiring|\bhr\b|human resources|payroll|talent|onboarding employees"), ("finance", r"financ|accounting|invoic|bank|stock|invest|\btax|payment|billing|equity|ledger|trading|expense"),
         ("commerce", r"sales|market(?:ing|er)|crm|\bseo\b|advertis|campaign|e-?commerce|shopify|store|customer|brand|leads?\b"), ("jeux", r"\bgame|unity\b|unreal|godot|roblox"), ("3d", r"\b3d\b|\bcad\b|manufactur|fusion 360|blender"),
         ("electronique", r"arduino|embedded|firmware|pcb|hardware"), ("video", r"video|remotion|movie|caption"), ("musique", r"music|audio|sound|speech|voice|podcast"), ("image", r"design|figma|image|visual|creative|canva|ui kit|illustrat|brand assets"),
         ("cartes", r"\bmaps?\b|geospatial|location data|places"), ("etudes", r"learn|course|teach|education|student|tutor"), ("langues", r"translat|locali[sz]ation"), ("securite", r"security|vulnerab|threat|secrets?\b|pentest|malware|soc\b"),
         ("communication", r"slack|email|e-mail|gmail|meeting|calendar|chat with|messag|teams\b|discord|telegram|zoom"), ("donnees", r"database|\bsql\b|postgres|data (?:warehouse|pipeline|analy|platform)|analytics|snowflake|bigquery|dashboard|spreadsheet"),
         ("bureau", r"notion|document|productivity|project management|task|note-?tak|airtable|office|workspace|knowledge base|wiki"), ("dev", r"code|develop|deploy|api\b|sdk|debug|test|git|cloud|framework|language server|monitor|observab|infrastructure")]
CATEGORY = {"development": "dev", "deployment": "dev", "monitoring": "dev", "testing": "dev", "migration": "dev", "developer tools": "dev", "database": "donnees", "data & analytics": "donnees", "security": "securite", "design": "image", "creativity": "image", "math": "sciences",
            "scientific research": "sciences", "learning": "etudes", "education & research": "etudes", "location": "cartes", "finance": "finance", "communication": "communication", "productivity": "bureau", "automation": "bureau", "business & operations": "commerce"}
REPO = re.compile(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}")
SHA = re.compile(r"[0-9a-f]{40}")
VARIABLE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}")
ROOT = re.compile(r"\$\{(?:CLAUDE_PLUGIN_ROOT|CODEX_PLUGIN_ROOT|PLUGIN_ROOT)\}")


def loads(text):
    try:
        data = json.loads(str(text or "").lstrip("\ufeff"))
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def github(url):
    """« https://github.com/x/y/tree/main/z », « x/y » -> (« x/y », branche, sous-dossier)."""
    text = re.sub(r"[?#].*$", "", str(url or "").strip()).rstrip("/")
    m = re.fullmatch(r"(?:(?:https?://)?(?:www\.)?github\.com/|git@github\.com:|git\+https://github\.com/)?([\w.-]{1,100}/[\w.-]{1,100}?)(?:\.git)?(?:/(?:tree|blob)/([\w.-]+)(?:/(.*))?)?", text)
    if not m or not REPO.fullmatch(m[1]):
        raise ValueError("Adresse GitHub attendue, par exemple https://github.com/auteur/projet.")
    folder = (m[3] or "").strip("/")
    if ".." in folder.split("/"):
        raise ValueError("Adresse GitHub incorrecte.")
    return m[1], m[2] or "HEAD", folder


def domains_of(text, category=""):
    """Au plus deux domaines, d'après la catégorie donnée par le catalogue et les mots de la fiche."""
    first, text = CATEGORY.get(str(category or "").lower()), str(text).lower()
    found = [d for d, words in GUESS if re.search(words, text)]
    if first in ("dev", "bureau"):                       # catégories fourre-tout : les mots de la fiche en disent plus
        found = [d for d in found if d != first][:1] + [first] if first == "bureau" else [first] + [d for d in found if d in ("jeux", "donnees", "securite", "image", "3d")][:1]
    elif first:
        found = [first] + [d for d in found if d != first][:1]
    return found[:2] or ["autre"]


# ---------------------------------------------------------------------- catalogues
def marketplace(data, repo, sha, origin):
    """Fiches d'un catalogue de plugins, quel que soit son format."""
    base, out = str((data.get("metadata") or {}).get("pluginRoot") or "").strip("./"), []
    for x in data.get("plugins") or []:
        if not isinstance(x, dict) or not x.get("name"):
            continue
        source, entry = x.get("source"), {}
        if isinstance(source, str):
            entry = {"repo": repo, "sha": sha, "path": "/".join(p for p in (base, source.removeprefix("./").strip("/")) if p)}
        elif isinstance(source, dict):
            kind = source.get("source")
            if kind == "local":
                entry = {"repo": repo, "sha": sha, "path": str(source.get("path") or "").removeprefix("./").strip("/")}
            elif kind in ("url", "git-subdir", "github"):
                try:
                    where, _, _ = github(source.get("url") or source.get("repo"))
                except ValueError:
                    continue
                entry = {"repo": where, "sha": str(source.get("sha") or ""), "ref": str(source.get("ref") or ""), "path": str(source.get("path") or "").removeprefix("./").strip("/")}
        if not entry or ".." in entry.get("path", "").split("/"):
            continue                                       # une source qui demande de lancer une commande n'est pas suivie
        face, text = x.get("interface") or {}, str(x.get("description") or "")
        only = [str(s).removeprefix("./").strip("/") for s in x["skills"]][:60] if isinstance(x.get("skills"), list) else []
        out.append({"id": slug(x["name"]), "title": str(x.get("displayName") or face.get("displayName") or x["name"])[:80], "text": text[:700], "domains": domains_of(f"{x['name']} {text} {' '.join(map(str, x.get('tags') or []))}", x.get("category")), "origins": [origin],
                    **{k: v for k, v in entry.items() if v}, "url": f"https://github.com/{entry['repo']}", **({"version": str(x["version"])[:40]} if x.get("version") else {}), **({"only": only} if only else {}), "install": {"kind": "pack"}})
    return out


def merge(rows, entry, first=False):
    """Une seule fiche par plugin. ``first`` : la fiche d'Atlas passe devant, celle du catalogue reste comme texte d'origine."""
    old = rows.get(entry["id"])
    if not old:
        rows[entry["id"]] = entry
        return
    origins = list(dict.fromkeys((entry if first else old)["origins"] + (old if first else entry)["origins"]))
    best, other = (entry, old) if first else (old, entry)
    rows[entry["id"]] = {**({"text": other["text"]} if first and other.get("text") else {}), **best, "origins": origins}


# ---------------------------------------------------------------------- contenu d'un plugin
def servers_of(info, read):
    """Connecteurs déclarés par un plugin. ``read(chemin)`` donne le texte d'un fichier du plugin, ou rien."""
    said, out = info.get("mcpServers"), {}
    for part in said if isinstance(said, list) else [said] if said else ["./.mcp.json"]:
        data = part if isinstance(part, dict) else loads(read(str(part).removeprefix("./"))) if ".." not in str(part) else {}
        data = data.get("mcpServers") if isinstance(data.get("mcpServers"), dict) else data
        out.update({str(k)[:60]: v for k, v in data.items() if isinstance(v, dict) and (v.get("command") or "url" in v)})
    return dict(list(out.items())[:20])


def plan(key, s):
    """Ce qu'Atlas fera d'un connecteur : {key, kind, …}. ``refused`` explique en clair pourquoi il ne peut pas le prendre."""
    row = {"key": key, "env": [], "args": []}

    def ask(name, secret=True):
        if name not in [e["name"] for e in row["env"]]:
            row["env"].append({"name": name, "label": name.replace("_", " ").capitalize(), "secret": secret})

    def fill(text):
        return VARIABLE.sub(lambda m: m[2] if m[2] is not None else (ask(m[1]), "${coffre:" + m[1] + "}")[1], text)
    if "url" in s:
        url = VARIABLE.sub(lambda m: m[2] if m[2] is not None else m[0], str(s.get("url") or ""))
        if not url:
            return {**row, "kind": "refused", "why": "son adresse n'est pas donnée : c'est à toi de la fournir, dans « Connecteurs »."}
        if s.get("type") == "sse":
            return {**row, "kind": "refused", "why": "il utilise une ancienne façon de communiquer, qu'Atlas ne prend pas en charge."}
        try:
            row["url"] = check_url(url)
        except ValueError:
            return {**row, "kind": "refused", "why": "son adresse n'est pas une adresse sécurisée complète."}
        found = VARIABLE.findall(json.dumps(s.get("headers") or {}))
        if found:
            ask(found[0][0])
        return {**row, "kind": "remote"}
    command = re.split(r"[\\/]", str(s.get("command") or ""))[-1].lower().removesuffix(".exe").removesuffix(".cmd")
    args = [str(a)[:500] for a in s.get("args") or []][:40]
    for k, v in (s.get("env") or {}).items() if isinstance(s.get("env"), dict) else []:
        found = VARIABLE.fullmatch(str(v))
        if found and found[2] is None:
            ask(str(k)[:80])
        elif not ROOT.search(str(v)):
            row["env"].append({"name": str(k)[:80], "label": str(k), "secret": False, "value": VARIABLE.sub(lambda m: m[2] or "", str(v))[:500]})
    if command in ("npx", "uvx"):
        at = package_at({"command": command, "args": args})
        if not at or "git+" in " ".join(args):
            return {**row, "kind": "refused", "why": "son programme n'est pas publié sous une forme vérifiable."}
        place, name, version = at
        rest = args[place + 1:]
        script = rest.pop(0) if rest and place and args[place - 1] in ("--from", "--package", "-p") else ""
        return {**row, "kind": "npm" if command == "npx" else "pypi", "package": name, **({"version": version} if version else {}), "script": script, "args": [fill(a) for a in rest]}
    if command in ("node", "python", "python3", "py") and args and ROOT.search(args[0]):
        return {**row, "kind": "node" if command == "node" else "python", "args": [ROOT.sub("{plugin}", a) if ROOT.search(a) else fill(a) for a in args]}
    if ROOT.search(str(s.get("command"))):
        return {**row, "kind": "refused", "why": "il lance un programme tout fait, qu'Atlas ne peut pas vérifier."}
    return {**row, "kind": "refused", "why": f"il demande le programme « {command[:40]} », qu'Atlas n'installe pas."}


def summary(servers):
    """Version courte pour le catalogue : le nom et la sorte de chaque connecteur."""
    return [{"key": p["key"], "kind": p["kind"], **({"why": p["why"]} if p["kind"] == "refused" else {}), **({"url": p["url"]} if p["kind"] == "remote" else {})} for p in (plan(k, s) for k, s in servers.items())]


def scan(folder, only=()):
    """Contenu d'un plugin déjà extrait : {info, servers, kind, skills, agents, hooks, languages, programs}."""
    from .skill_import import scan_tree
    folder = Path(folder)

    def read(name):
        try:
            f = (folder / name).resolve()
            return f.read_text(encoding="utf-8", errors="replace") if folder.resolve() in f.parents and f.stat().st_size < 1_000_000 else ""
        except OSError:
            return ""
    info = loads(read(".claude-plugin/plugin.json")) or loads(read(".codex-plugin/plugin.json")) or loads(read("pack.json"))
    codex = not (folder / ".claude-plugin/plugin.json").is_file() and (folder / ".codex-plugin/plugin.json").is_file()
    market = loads(read(".claude-plugin/marketplace.json")) or loads(read(".agents/plugins/marketplace.json"))
    skills, agents = scan_tree(folder)
    if only:
        skills = [s for s in skills if any(s[0].as_posix().startswith(o + "/") for o in only)]
    return {"info": info, "format": "Codex" if codex else "Claude" if info else "", "market": market, "servers": [plan(k, s) for k, s in servers_of(info, read).items()], "skills": skills, "agents": agents, "read": read,
            "hooks": bool(info.get("hooks")) or (folder / "hooks/hooks.json").is_file(), "apps": bool(info.get("apps")) or (folder / ".app.json").is_file()}


def project(read):
    """Dépôt qui est lui-même un programme de connecteur : (sorte, nom du paquet, programme), ou None."""
    data = loads(read("package.json"))
    if data.get("name") and (data.get("bin") or "mcp" in json.dumps(data).lower()):
        return "npm", str(data["name"]), "", bool(data.get("private"))
    text = read("pyproject.toml")
    name = re.search(r'(?m)^name\s*=\s*["\']([\w.-]+)["\']', text)
    if name and "mcp" in text.lower():
        rule = re.search(r'requires-python\s*=\s*["\']([^"\']+)', text)
        return "pypi", name[1], rule[1] if rule else "", False
    return None


def head_sha(repo, ref="HEAD"):
    """Numéro du dernier commit d'une branche, d'une étiquette ou de la branche principale, par l'adresse publique que lit git."""
    import urllib.error
    import urllib.request
    if not REPO.fullmatch(repo):
        raise ValueError("Dépôt incorrect.")
    if SHA.fullmatch(ref):
        return ref
    try:
        with urllib.request.urlopen(urllib.request.Request(f"https://github.com/{repo}.git/info/refs?service=git-upload-pack", headers={"User-Agent": "git/2.40 Atlas-IA-Local"}), timeout=25) as r:
            text = r.read(20_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        raise ValueError("Ce dépôt GitHub est introuvable ou privé.") from exc
    except OSError as exc:
        raise ValueError("GitHub ne répond pas. Vérifie Internet.") from exc
    refs = {m[2]: m[1] for m in re.finditer(r"([0-9a-f]{40}) ([^\0\n]+)", text)}
    for name in (ref, "refs/heads/" + ref, "refs/tags/" + ref + "^{}", "refs/tags/" + ref):
        if name in refs:
            return refs[name]
    raise ValueError("Cette branche n'existe pas dans ce dépôt.")
