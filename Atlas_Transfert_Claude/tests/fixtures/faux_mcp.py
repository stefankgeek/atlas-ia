"""Faux serveur MCP (stdio) pour les tests : outils « additionner » et « crier »."""
import json
import sys

TOOLS = [{"name": "additionner", "description": "Additionne a et b",
          "inputSchema": {"type": "object", "properties": {"a": {"type": "number"}, "b": {"type": "number"}}, "required": ["a", "b"]}},
         {"name": "crier", "description": "Met le texte en majuscules",
          "inputSchema": {"type": "object", "properties": {"texte": {"type": "string"}}}}]

for line in sys.stdin:
    msg = json.loads(line)
    if "id" not in msg:
        continue
    m, p = msg.get("method"), msg.get("params") or {}
    if m == "initialize":
        res = {"protocolVersion": p.get("protocolVersion"), "capabilities": {"tools": {}}, "serverInfo": {"name": "faux", "version": "1"}}
    elif m == "tools/list":
        res = {"tools": TOOLS}
    elif m == "tools/call":
        a = p.get("arguments") or {}
        if p["name"] == "additionner":
            res = {"content": [{"type": "text", "text": str(a["a"] + a["b"])}]}
        else:
            res = {"content": [{"type": "text", "text": str(a.get("texte", "")).upper()}], "isError": False}
    else:
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32601, "message": "inconnu"}}) + "\n")
        sys.stdout.flush()
        continue
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": res}) + "\n")
    sys.stdout.flush()
