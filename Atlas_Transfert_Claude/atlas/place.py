"""v0.71.0 : une IA qui ne trouve pas sa place en mémoire est rechargée autrement, au lieu d'afficher l'erreur du moteur.

Ollama ne voit pas ce que les autres programmes occupent sur une carte AMD : il croit la carte libre, puis le chargement échoue.
Atlas libère alors ses propres IA, raccourcit le contexte, partage l'IA avec le processeur, et retient un moment ce qui a marché."""
import re
import time

FULL = re.compile(r"out[- ]of[- ]memory|failed to allocate|unable to allocate|cannot allocate|erroroutofdevicememory|more system memory|insufficient memory", re.I)
KEEP = 1800                 # secondes pendant lesquelles le réglage réduit est gardé : un chargement raté prend jusqu'à une minute et demie
SMALLEST = 4096


def is_full(error):
    return bool(FULL.search(str(error)))


def needed(payload):
    """Tokens dont cette demande a besoin, estimés largement : ce qui est relu, et une vraie place pour répondre."""
    text = sum(len(str(m.get("content") or "")) for m in payload["messages"]) + len(str(payload.get("tools") or ""))
    images = sum(len(m.get("images") or ()) for m in payload["messages"])
    return text / 2.8 + images * 1200 + min(int(payload["options"].get("num_predict", 1024)), 1024)


def attempts(payload, layers, share_ok, cpu_ok):
    """Réglages à essayer, du plus rapide au plus lent : [(options, phrase)]. ``layers`` : couches de l'IA, 0 si inconnu."""
    ctx, need = int(payload["options"].get("num_ctx", 8192)), needed(payload)
    small = next((c for c in (SMALLEST, 8192, 16384) if need <= c < ctx), ctx)
    rows = [({"num_ctx": small}, f"contexte réduit de {ctx} à {small} tokens")] if small < ctx else []
    if layers and share_ok:
        rows.append(({"num_ctx": small, "num_gpu": max(1, layers // 2)}, "IA partagée entre la carte et le processeur, donc plus lente"))
    if layers and cpu_ok:
        rows.append(({"num_ctx": small, "num_gpu": 0}, "IA calculée par le processeur, donc bien plus lente"))
    return rows


def go(value):
    return f"{value:.1f}".replace(".", ",")


OURS = ("ollama", "llama-server", "python", "atlas")


def culprits(space):
    """Phrase qui nomme les programmes extérieurs qui gardent au moins 1 Go de la carte ou 2 Go de mémoire vive, ou « »."""
    parts = []
    for key, least, where in (("holders", 1, "sur la carte"), ("ram", 2, "en mémoire vive")):
        held = [(n, g) for n, g in (space or {}).get(key, ()) if g >= least and not n.lower().startswith(OURS)][:3]
        if held:
            parts.append(where + ", " + ", ".join(f"{n} ({go(g)} Go)" for n, g in held))
    if not parts:
        return ""
    wsl = " (vmmem est la machine virtuelle de Docker ou WSL)" if "vmmem" in " ".join(parts).lower() else ""
    return " Programmes qui prennent la place : " + " ; ".join(parts) + wsl + "."


class NoRoom(Exception):
    """Ni la carte ni la mémoire vive n'ont la place : charger quand même remplirait la mémoire du PC avant d'échouer."""


def fit(payload, layers, size, card, ram, kv8=False):
    """Réglages réduits à prendre d'emblée quand la place réellement libre sur la carte ne suffit pas, sinon ({}, "")."""
    if not layers or not size:
        return {}, ""
    ctx, weights = int(payload["options"].get("num_ctx", 8192)), size * 1e9 / 2 ** 30
    cost = lambda c: weights + (0.17 if size < 12 else 0.30) * (0.55 if kv8 else 1) * c / 1000
    room = card - 0.7                                              # calculs de l'IA et images de l'écran
    if cost(ctx) <= room:
        return {}, ""
    small = next((c for c in (SMALLEST, 8192, 16384) if needed(payload) <= c < ctx), ctx)
    best = next((c for c in (16384, 8192, 4096) if small <= c < ctx and cost(c) <= room), 0)
    if best:
        return {"num_ctx": best}, f"contexte réduit de {ctx} à {best} tokens"
    share = max(0.0, room / cost(small))
    if ram < weights * (1 - share) + 2:
        raise NoRoom
    return {"num_ctx": small, "num_gpu": int(layers * share)}, "IA partagée entre la carte et le processeur, donc plus lente"


class Tight:
    """Réglages réduits qui ont marché, par IA, gardés une demi-heure."""

    def __init__(self):
        self.rows = {}

    def get(self, model):
        options, until = self.rows.get(model, ({}, 0))
        return options if time.monotonic() < until else {}

    def keep(self, model, options):
        self.rows[model] = (options, time.monotonic() + KEEP)

    def forget(self, model):
        self.rows.pop(model, None)

    def cap(self, model, ctx):
        return min(ctx, self.get(model).get("num_ctx", ctx))
