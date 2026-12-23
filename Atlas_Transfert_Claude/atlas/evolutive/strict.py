"""Garde d'indépendance stricte : vérifie techniquement qu'aucun LLM n'est appelé.

Utilise un « audit hook » Python (PEP 578), qui ne peut pas être retiré une fois installé :
- mode strict : toute connexion réseau et tout import d'un client LLM sont refusés et comptés ;
- autres modes : les appels aux ports Ollama d'ATLAS sont seulement comptés (usage des professeurs).
"""
import sys
import threading
import time

LLM_PORTS = {11434, 11435}
FORBIDDEN_MODULES = ("atlas.ollama", "atlas.brain", "atlas.local_backend", "atlas.assistant", "transformers",
                     "ollama", "openai", "anthropic", "llama_cpp", "vllm")

_state = {"installed": False, "strict": False, "store": None, "blocked": 0, "counted": 0}
_local = threading.local()


def _record(allowed, target):
    store = _state["store"]
    if store is None or getattr(_local, "busy", False):
        return
    _local.busy = True
    try:
        store.execute("INSERT INTO llm_calls(ts,mode,allowed,target) VALUES(?,?,?,?)",
                      (time.time(), "strict" if _state["strict"] else "normal", int(allowed), str(target)[:200]))
    except Exception:
        pass
    finally:
        _local.busy = False


def _hook(event, args):
    if event == "socket.connect":
        addr = args[1] if len(args) > 1 else None
        port = addr[1] if isinstance(addr, tuple) and len(addr) > 1 else None
        if _state["strict"]:
            _state["blocked"] += 1
            _record(False, addr)
            raise PermissionError("Indépendance stricte : connexion refusée (aucun LLM ni réseau).")
        if port in LLM_PORTS:
            _state["counted"] += 1
            _record(True, addr)
    elif event == "import" and _state["strict"]:
        name = args[0] if args else ""
        if isinstance(name, str) and any(name == m or name.startswith(m + ".") for m in FORBIDDEN_MODULES):
            _state["blocked"] += 1
            _record(False, "import " + name)
            raise ImportError(f"Indépendance stricte : module {name} interdit.")


def install(store, strict):
    """À appeler une seule fois au démarrage du processus de travail."""
    _state["store"] = store
    _state["strict"] = bool(strict)
    if not _state["installed"]:
        sys.addaudithook(_hook)
        _state["installed"] = True


def counters():
    return {"strict": _state["strict"], "blocked": _state["blocked"], "counted": _state["counted"]}
