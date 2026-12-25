"""Packs (v0.36.0) : un fichier .zip qui réunit des skills, des agents et des connecteurs. Les plugins de Claude Code ont la même forme.

Rien d'un pack ne s'exécute à l'import : les skills arrivent désactivés et sans leurs scripts, les connecteurs arrivent coupés.
"""
import io
import json
import re
import tempfile
import time
import zipfile
from pathlib import Path, PurePosixPath

from .skill_import import _safe_extract_md, install_tree
from .skills import render, slug

MAX_PACK, MAX_ENTRIES = 20 * 1024 * 1024, 5000


def _rooted(raw):
    """Archive dont tout le contenu est sous un seul dossier, comme l'attend l'import de skills."""
    try:
        src = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise ValueError("Ce fichier n'est pas un pack : un .zip est attendu.") from exc
    with src:
        rows = [i for i in src.infolist() if not i.is_dir()]
        if len(rows) > MAX_ENTRIES or sum(i.file_size for i in rows) > 10 * MAX_PACK:
            raise ValueError("Pack trop gros.")
        roots = {PurePosixPath(i.filename).parts[0] for i in rows if PurePosixPath(i.filename).parts}
        if len(roots) == 1 and all(len(PurePosixPath(i.filename).parts) > 1 for i in rows) and not roots & {"skills", "agents", ".claude-plugin"}:
            return raw, roots.pop()
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
            for i in rows:
                if i.file_size <= 2_000_000:
                    dst.writestr("pack/" + i.filename.lstrip("/"), src.read(i))
        return out.getvalue(), "pack"


def _json(z, name):
    try:
        data = json.loads(z.read(name).decode("utf-8-sig")) if z.getinfo(name).file_size < 500_000 else {}
        return data if isinstance(data, dict) else {}
    except (KeyError, ValueError, zipfile.BadZipFile):
        return {}


def load(raw, filename, library, connectors):
    if len(raw) > MAX_PACK:
        raise ValueError("Pack trop gros (20 Mo au plus).")
    raw, root = _rooted(raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info = _json(z, f"{root}/.claude-plugin/plugin.json") or _json(z, f"{root}/pack.json")
        config = _json(z, f"{root}/.mcp.json")
    servers = info.get("mcpServers") if isinstance(info.get("mcpServers"), dict) else config.get("mcpServers", config)
    name = slug(str(info.get("name") or Path(filename).stem)) or "pack"
    with tempfile.TemporaryDirectory() as t:
        _safe_extract_md(raw, t)
        got = install_tree(t, "pack/" + name, library.dirs["skill"], library.dirs["agent"], repo_license="Pack ajouté par toi")
    for kind in ("skill", "agent"):             # pas de lien GitHub : ce pack vient d'un fichier
        f = library.dirs[kind] / "_bibliotheque" / slug("pack--" + name) / "SOURCE.json"
        if f.is_file():
            d = json.loads(f.read_text(encoding="utf-8"))
            d["url"] = ""
            for e in d["entries"].values():
                e["url"] = ""
            f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    library.reload()
    added, refused = [], []
    known = {s["name"] for s in connectors.cfg["servers"]}
    for key, s in list(servers.items() if isinstance(servers, dict) else [])[:20]:
        label = f"{name} : {key}"[:80]
        if not isinstance(s, dict) or label in known:
            continue
        env = {str(k): "" if re.search(r"\$\{", str(v)) else str(v) for k, v in (s.get("env") or {}).items()} if isinstance(s.get("env") or {}, dict) else {}
        if "${CLAUDE_PLUGIN_ROOT}" in json.dumps([s.get("command"), s.get("args")]):
            refused.append(f"{key} : ce connecteur a besoin d'un programme du pack, qu'Atlas n'installe pas.")
            continue
        try:
            connectors.add({"name": label, "command": s.get("command", ""), "args": s.get("args") or [], "env": env, "url": s.get("url", ""), "enabled": False})
            added.append(key)
        except ValueError as exc:
            refused.append(f"{key} : {exc}")
    if not (got["skills"] or got["agents"] or added or got["duplicates"]):
        raise ValueError("Rien d'utilisable dans ce fichier : ni skill, ni agent, ni connecteur." + (" " + " ".join(refused) if refused else ""))
    return {"name": name, "description": str(info.get("description", ""))[:300], "skills": got["skills"], "agents": got["agents"], "duplicates": got["duplicates"], "connectors": added, "refused": refused}


def build(name, library, connectors, skills=(), servers=()):
    """Pack à partager. Les clés, mots de passe et variables des connecteurs n'y sont jamais."""
    key = slug(name)
    if not key:
        raise ValueError("Donne un nom au pack.")
    out, count = io.BytesIO(), 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{key}/.claude-plugin/plugin.json", json.dumps({"name": key, "description": str(name)[:200], "version": time.strftime("%Y.%m.%d")}, ensure_ascii=False, indent=1))
        for ident in list(skills)[:100]:
            it = library.get(ident)
            if it["origin"] != "user":
                raise ValueError("Un pack ne contient que tes propres skills et agents.")
            text = render({k: it[k] for k in ("name", "description", "category", "tools") if it.get(k)}
                          | ({"skills": [s.rsplit(":", 1)[-1].rsplit("/", 1)[-1] for s in it["skills"]], "ia": it["ia"], **({} if it["droits"] is None else {"droits": it["droits"] or "aucun"})} if it["kind"] == "agent" else {}), it["body"])
            z.writestr(f"{key}/skills/{slug(it['name'])}/SKILL.md" if it["kind"] == "skill" else f"{key}/agents/{slug(it['name'])}.md", text)
            count += 1
        rows = {}
        for sid in list(servers)[:20]:
            s = connectors.get(sid)
            rows[s["id"]] = {"type": "http", "url": s["url"]} if s.get("url") else {"command": s["command"], "args": s["args"], **({"env": {k: "${" + k + "}" for k in s["env"]}} if s.get("env") else {})}
        if rows:
            z.writestr(f"{key}/.mcp.json", json.dumps({"mcpServers": rows}, ensure_ascii=False, indent=1))
    if not count and not rows:
        raise ValueError("Choisis au moins un skill, un agent ou un connecteur.")
    return key + ".zip", out.getvalue()
