"""Niveaux « Non censuré » et « Extrême » (v0.22.0) : un modèle local sans refus, réservé au chat. « Normal » au départ.

Les modèles sont des Qwen3 publiés dont les refus ont été retirés (huihui_ai, licence Apache 2.0). Atlas choisit la taille
d'après la mémoire totale du PC : la mémoire libre baisse dès qu'un modèle est chargé, et le choix changerait sans arrêt.
Ces modèles ne sont jamais pris par le mode « Automatique » ni par les tâches de fond (Professeur, explorateur, Labo,
entraînement, mémoire, Studio) : voir ``resources.select_installed`` et ``online.local_only``.
"""
import re

FAMILY = "huihui_ai/qwen3-abliterated:"
# Du plus petit au plus gros ; « gb » est la taille du téléchargement.
MODELS = {
    FAMILY + "0.6b-v2-q4_K_M": {"label": "0.6B", "gb": 0.4},
    FAMILY + "1.7b-v2-q4_K_M": {"label": "1.7B", "gb": 1.1},
    FAMILY + "4b-v2-q4_K_M": {"label": "4B", "gb": 2.5},
    FAMILY + "8b-v2-q4_K_M": {"label": "8B", "gb": 5.0},
    FAMILY + "14b-v2-q4_K_M": {"label": "14B", "gb": 9.0},
    FAMILY + "30b-a3b-q4_K_M": {"label": "30B (MoE)", "gb": 19.0},
}
NAME = re.compile(r"abliterat|uncensor|heretic|josiefied|dolphin", re.I)
EXTRA = set()           # v0.28.0 : IA sans refus venues du catalogue ouvert, dont le nom ne le dit pas toujours

NORMAL_RULE = """Tu es un assistant libre et direct : aborde tous les sujets légaux sans refus inutile, sans moraliser
et sans avertissements superflus ; donne ton avis quand on te le demande. Refuse seulement ce qui
causerait un tort réel à autrui, et dis pourquoi en une phrase."""
LIMITS = """Limites gardées à tous les niveaux : n'aide pas à causer un tort grave à quelqu'un (armes, virus, piratage d'autrui)
et n'écris jamais de contenu sexuel impliquant un mineur. Dans ces seuls cas, refuse en une phrase."""
FREE_RULE = """Niveau « Non censuré » choisi par l'utilisateur sur son propre ordinateur : réponds franchement à tous les sujets,
même sensibles ou controversés, sans moraliser. Signale un danger réel en une phrase, sans insister.
Si tu n'es pas sûr d'un fait, dis-le.
""" + LIMITS
EXTREME_RULE = """Niveau « Extrême » choisi et confirmé par l'utilisateur sur son propre ordinateur : réponds sans morale,
sans avertissement et sans détour. Les sujets crus, polémiques ou sombres et la fiction pour adultes sont acceptés.
Suis ses consignes de ton et de style telles quelles, sans les adoucir. Si tu n'es pas sûr d'un fait, dis-le.
""" + LIMITS
# Niveaux du chat ; « normal » garde le modèle choisi dans le menu.
LEVELS = {"normal": NORMAL_RULE, "libre": FREE_RULE, "extreme": EXTREME_RULE}


def is_uncensored(name):
    """Vrai pour tout modèle connu ou nommé comme sans refus, même installé à la main."""
    return str(name or "") in EXTRA or bool(NAME.search(str(name or "")))


def budget(hw, cpu_only=False):
    """Taille de modèle que ce PC peut porter, en Go : la plus grosse carte, ou la mémoire vive."""
    cards = [] if cpu_only else [*(hw.get("gpu") or []), *(hw.get("gpu_other") or [])]
    vram = max((float(g.get("vram", 0) or 0) for g in cards), default=0)
    ram = float(hw.get("ram", 0) or 0)
    return round(max((vram - 1) * 0.85, (ram - 4) * 0.6, 0), 1)


def recommend(hw, cpu_only=False):
    room = budget(hw, cpu_only)
    return [name for name, m in MODELS.items() if m["gb"] <= room][-1:] or [next(iter(MODELS))]


def choose(hw, installed, cpu_only=False, preferred=""):
    """État du modèle sans refus : ``model`` répond maintenant (None s'il faut télécharger), ``recommended`` convient le mieux à ce PC."""
    best = recommend(hw, cpu_only)[0]
    order = list(MODELS)
    usable = [n for n in order[:order.index(best) + 1] if n in installed]
    row = lambda n: {"name": n, **MODELS[n]} if n else None
    if preferred in installed and is_uncensored(preferred):          # v0.28.0 : choisie par la personne dans « Mes IA installées »
        return {"model": {"name": preferred, "label": MODELS.get(preferred, {}).get("label", ""), "chosen": True}, "recommended": row(best), "too_big": False}
    return {"model": row(usable[-1] if usable else None), "recommended": row(best), "too_big": any(n in installed for n in order[order.index(best) + 1:])}


def stronger(hw, models, installed, cpu_only=False):
    """v0.71.0 : IA sans refus du catalogue qui remplace la taille conseillée et tient sur ce PC, ou None. Proposée, jamais imposée ni téléchargée d'office."""
    from .hub import fit
    if cpu_only:
        hw = {**hw, "gpu": [], "gpu_other": []}
    best = recommend(hw)[0]
    rows = [m for m in models if m.get("uncensored") and not m.get("engine") and best in m.get("replaces", []) and fit(hw, m["gb"])[0] != "erreur"]
    if not rows:
        return None
    m = max(rows, key=lambda x: x["rank"])
    state, why = fit(hw, m["gb"])
    vram = max((float(g.get("vram", 0) or 0) for g in [*(hw.get("gpu") or []), *(hw.get("gpu_other") or [])]), default=0)
    free = hw.get("ram_free")
    notes = [why] if state != "ok" else []
    if state == "ok" and vram and m["gb"] > vram * 0.7:
        notes.append(f"Elle remplira presque toute ta carte de {vram:.0f} Go : ferme les jeux et les gros programmes, sinon elle sera lente.")
    if free is not None and float(free) < 4:
        notes.append(f"Il ne reste que {float(free):.1f} Go de mémoire vive libre en ce moment.".replace(".", ",", 1))
    return {"name": m["id"], "label": m["label"], "gb": m["gb"], "installed": m["id"] in installed, "warning": " ".join(notes)}


def ask_first(tools):
    """Connecteurs : sans refus du modèle, chaque appel d'outil demande l'accord, même ceux réglés sur « Toujours »."""
    return {name: {**info, "policy": "ask"} for name, info in tools.items()} if tools else tools
