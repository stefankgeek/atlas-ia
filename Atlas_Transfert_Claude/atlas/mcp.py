"""Connecteurs MCP (v0.9.7) : Atlas parle aux serveurs Model Context Protocol, comme Claude.

Un connecteur est un programme local lancé par Atlas (transport « stdio » : JSON-RPC 2.0, un message
par ligne). Atlas liste ses outils (tools/list) et les propose au modèle local, qui peut les appeler
(tools/call). Rien n'est lancé sans que l'utilisateur ait ajouté et activé le connecteur, et chaque
outil a sa règle : « Demander » (par défaut : une carte Autoriser / Refuser s'affiche dans le chat),
« Toujours autoriser » ou « Désactivé ».

Seul le transport stdio est géré pour l'instant (pas les serveurs HTTP distants)."""
import json
import os
import queue
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

PROTOCOL = "2025-06-18"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
POLICIES = ("ask", "auto", "off")
MAX_RESULT = 12000
SEP = "__"


def presets(work):
    """Connecteurs proposés en un clic (paquets officiels du projet MCP, Node.js ou uv requis)."""
    work = str(work)
    return [
        {"id": "fichiers", "name": "Fichiers (Documents/Atlas)", "command": "npx",
         "args": ["-y", "@modelcontextprotocol/server-filesystem", work],
         "help": "Lire, chercher et écrire des fichiers dans Documents/Atlas seulement. Node.js requis."},
        {"id": "web", "name": "Lecture de pages web (fetch)", "command": "uvx", "args": ["mcp-server-fetch"],
         "help": "Télécharge une page web et la convertit en texte. uv (Python) requis."},
        {"id": "git", "name": "Git (dépôt local)", "command": "uvx", "args": ["mcp-server-git", "--repository", work],
         "help": "Historique, différences et commits d'un dépôt Git local. uv requis."},
        {"id": "memoire", "name": "Graphe de connaissances", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-memory"],
         "help": "Mémoire structurée (entités et relations) gérée par le serveur MCP. Node.js requis."},
        {"id": "heure", "name": "Date et fuseaux horaires", "command": "uvx", "args": ["mcp-server-time"],
         "help": "Heure actuelle et conversions de fuseaux. uv requis."},
    ]


def list_lines(stream):
    """Lignes d'un flux jusqu'à sa fermeture, sans erreur si Atlas le ferme pendant la lecture."""
    while True:
        try:
            line = stream.readline()
        except (ValueError, OSError):
            return
        if not line:
            return
        yield line


class MCPError(RuntimeError):
    pass


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")[:40]
    return s or "connecteur"


class Server:
    """Un processus serveur MCP (stdio)."""

    def __init__(self, cfg, cwd=None):
        self.cfg = cfg
        self.cwd = cwd
        self.proc = None
        self.tools = []
        self.info = {}
        self.error = ""
        self.lock = threading.Lock()
        self.pending = {}
        self.next_id = 1
        self.stderr = []

    # -------------------------------------------------------------- processus
    def start(self, timeout=60):
        exe = shutil.which(self.cfg["command"]) or self.cfg["command"]
        env = {**os.environ, **{str(k): str(v) for k, v in (self.cfg.get("env") or {}).items()}}
        try:
            self.proc = subprocess.Popen([exe, *map(str, self.cfg.get("args") or [])], stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=self.cwd, env=env,
                                         creationflags=NO_WINDOW, bufsize=0)
        except OSError as exc:
            raise MCPError(f"Impossible de lancer « {self.cfg['command']} » : {exc}. Le programme est-il installé ?") from exc
        threading.Thread(target=self._read, daemon=True).start()
        threading.Thread(target=self._read_err, daemon=True).start()
        r = self.request("initialize", {"protocolVersion": PROTOCOL, "capabilities": {},
                                        "clientInfo": {"name": "Atlas", "version": "0.9.7"}}, timeout=timeout)
        self.info = r.get("serverInfo", {})
        self.notify("notifications/initialized")
        self.refresh_tools()

    def refresh_tools(self):
        tools, cursor = [], None
        for _ in range(20):
            r = self.request("tools/list", {"cursor": cursor} if cursor else {})
            tools += r.get("tools", [])
            cursor = r.get("nextCursor")
            if not cursor:
                break
        self.tools = tools[:200]
        return self.tools

    def alive(self):
        return bool(self.proc and self.proc.poll() is None)

    def stop(self):
        proc, self.proc = self.proc, None
        if not proc:
            return
        if proc.poll() is None:
            try:
                proc.stdin.close()
                proc.wait(timeout=3)
            except Exception:
                proc.kill()
                try:
                    proc.wait(timeout=3)
                except Exception:
                    pass
        for f in (proc.stdin, proc.stdout, proc.stderr):
            try:
                f.close()
            except Exception:
                pass

    def _send(self, obj):
        if not self.alive():
            raise MCPError("Connecteur arrêté." + (" " + self.stderr[-1] if self.stderr else ""))
        data = (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")
        with self.lock:
            self.proc.stdin.write(data)
            self.proc.stdin.flush()

    def _read(self):
        out = self.proc.stdout
        for line in list_lines(out):
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            if isinstance(msg, dict) and "id" in msg and ("result" in msg or "error" in msg):
                q = self.pending.pop(msg["id"], None)
                if q:
                    q.put(msg)
            elif isinstance(msg, dict) and msg.get("method") and "id" in msg:
                # Requête du serveur (ping, sampling…) : seul ping est pris en charge.
                try:
                    self._send({"jsonrpc": "2.0", "id": msg["id"], **({"result": {}} if msg["method"] == "ping" else
                                {"error": {"code": -32601, "message": "Non pris en charge par Atlas"}})})
                except MCPError:
                    pass
        for q in list(self.pending.values()):
            q.put({"error": {"message": "Le connecteur s'est arrêté."}})

    def _read_err(self):
        err = self.proc.stderr
        for line in list_lines(err):
            self.stderr = (self.stderr + [line.decode("utf-8", "replace").strip()[:300]])[-20:]

    def notify(self, method, params=None):
        self._send({"jsonrpc": "2.0", "method": method, **({"params": params} if params else {})})

    def request(self, method, params=None, timeout=60):
        with self.lock:
            rid = self.next_id; self.next_id += 1
        q = queue.Queue()
        self.pending[rid] = q
        self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}})
        try:
            msg = q.get(timeout=timeout)
        except queue.Empty:
            self.pending.pop(rid, None)
            raise MCPError(f"Le connecteur n'a pas répondu à {method} en {timeout} s.")
        if "error" in msg:
            raise MCPError(str(msg["error"].get("message", msg["error"]))[:500])
        return msg.get("result") or {}

    def call(self, tool, arguments, timeout=120):
        r = self.request("tools/call", {"name": tool, "arguments": arguments or {}}, timeout=timeout)
        parts = []
        for c in r.get("content", []) or []:
            if c.get("type") == "text":
                parts.append(str(c.get("text", "")))
            elif c.get("type") == "resource":
                res = c.get("resource", {})
                parts.append(str(res.get("text", "")) or f"[ressource {res.get('uri', '')}]")
            else:
                parts.append(f"[contenu {c.get('type')} non affiché]")
        if r.get("structuredContent") and not parts:
            parts.append(json.dumps(r["structuredContent"], ensure_ascii=False))
        text = "\n".join(parts).strip() or "(aucun résultat)"
        return {"error": bool(r.get("isError")), "text": text[:MAX_RESULT] + ("\n[… tronqué]" if len(text) > MAX_RESULT else "")}


class Connectors:
    """Configuration (connecteurs.json dans le dossier de données) et serveurs démarrés à la demande."""

    def __init__(self, data_dir, work=None):
        self.path = Path(data_dir) / "connecteurs.json"
        self.work = Path(work) if work else Path.home()
        self.servers = {}
        self.lock = threading.RLock()
        self.cfg = self._load()

    def _load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("servers"), list):
                return data
        except (OSError, ValueError):
            pass
        return {"servers": []}

    def _save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.cfg, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)

    # -------------------------------------------------------------- configuration
    def get(self, sid):
        for s in self.cfg["servers"]:
            if s["id"] == sid:
                return s
        raise ValueError("Connecteur inconnu.")

    def add(self, data):
        name = str(data.get("name", "")).strip()[:80]
        command = str(data.get("command", "")).strip()[:300]
        if not name or not command:
            raise ValueError("Nom et commande obligatoires.")
        args = data.get("args") or []
        if isinstance(args, str):
            # « -y "C:\Mes documents" » : les guillemets groupent, les barres obliques inverses restent (Windows).
            args = [quoted or bare for quoted, bare in re.findall(r'"([^"]*)"|(\S+)', args)]
        if not isinstance(args, list) or len(args) > 40:
            raise ValueError("Arguments incorrects.")
        env = data.get("env") or {}
        if not isinstance(env, dict) or len(env) > 30:
            raise ValueError("Variables d'environnement incorrectes.")
        with self.lock:
            base = slug(data.get("id") or name); sid = base; n = 2
            while any(s["id"] == sid for s in self.cfg["servers"]):
                sid = f"{base}-{n}"; n += 1
            item = {"id": sid, "name": name, "command": command, "args": [str(a)[:500] for a in args],
                    "env": {str(k)[:80]: str(v)[:2000] for k, v in env.items()}, "enabled": True, "policies": {}}
            self.cfg["servers"].append(item); self._save()
        return item

    def update(self, sid, data):
        with self.lock:
            s = self.get(sid)
            if "enabled" in data:
                s["enabled"] = bool(data["enabled"])
                if not s["enabled"]:
                    self.stop(sid)
            if "policy" in data:
                tool, pol = str(data.get("tool", "")), str(data["policy"])
                if pol not in POLICIES:
                    raise ValueError("Règle inconnue.")
                s.setdefault("policies", {})[tool] = pol
            self._save()
            return s

    def delete(self, sid):
        with self.lock:
            self.stop(sid)
            self.cfg["servers"] = [s for s in self.cfg["servers"] if s["id"] != sid]
            self._save()

    # -------------------------------------------------------------- exécution
    def server(self, sid):
        with self.lock:
            cfg = self.get(sid)
            if not cfg.get("enabled"):
                raise MCPError("Connecteur désactivé.")
            srv = self.servers.get(sid)
            if srv and srv.alive():
                return srv
            srv = Server(cfg, cwd=str(self.work) if self.work.is_dir() else None)
            self.servers[sid] = srv
        try:
            srv.start()
        except Exception as exc:
            srv.error = str(exc); srv.stop()
            raise
        return srv

    def test(self, sid):
        start = time.monotonic()
        srv = self.server(sid)
        return {"server": srv.info, "tools": [{"name": t.get("name"), "description": (t.get("description") or "")[:300]} for t in srv.tools],
                "seconds": round(time.monotonic() - start, 2)}

    def stop(self, sid=None):
        with self.lock:
            for k in ([sid] if sid else list(self.servers)):
                srv = self.servers.pop(k, None)
                if srv:
                    srv.stop()

    def status(self):
        out = []
        for s in self.cfg["servers"]:
            srv = self.servers.get(s["id"])
            out.append({**s, "running": bool(srv and srv.alive()), "error": srv.error if srv else "",
                        "tools": [{"name": t.get("name"), "description": (t.get("description") or "")[:300],
                                   "policy": s.get("policies", {}).get(t.get("name"), "ask")} for t in (srv.tools if srv else [])]})
        return {"servers": out, "presets": presets(self.work)}

    def active(self):
        return any(s.get("enabled") for s in self.cfg["servers"])

    def tool_specs(self, errors=None):
        """Outils au format Ollama (fonction), nommés « connecteur__outil ». Démarre les connecteurs activés."""
        specs = {}
        for s in self.cfg["servers"]:
            if not s.get("enabled"):
                continue
            try:
                srv = self.server(s["id"])
            except Exception as exc:
                if errors is not None:
                    errors.append(f"Connecteur « {s['name']} » indisponible : {exc}")
                continue
            for t in srv.tools:
                name = t.get("name", "")
                if s.get("policies", {}).get(name) == "off":
                    continue
                full = (s["id"].replace("-", "_") + SEP + name)[:64]
                specs[full] = {"server": s["id"], "tool": name, "label": f"{s['name']} · {name}",
                               "policy": s.get("policies", {}).get(name, "ask"),
                               "spec": {"type": "function", "function": {
                                   "name": full, "description": (t.get("description") or name)[:1024],
                                   "parameters": t.get("inputSchema") or {"type": "object", "properties": {}}}}}
        return specs

    def call(self, server_id, tool, arguments):
        return self.server(server_id).call(tool, arguments)

    def close(self):
        self.stop()
