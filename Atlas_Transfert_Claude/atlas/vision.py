"""Vision (v0.25.0) : quel modèle local regarde les images jointes, et lequel proposer s'il n'y en a pas.

L'image ne quitte jamais le PC. La taille suit la mémoire totale du PC, comme pour ``uncensored`` : la mémoire libre baisse
dès qu'un modèle est chargé, et le conseil changerait sans arrêt.

Sur une carte AMD ou Intel, Ollama passe par Vulkan : les modèles de vision de 8 milliards de paramètres ou plus peuvent y planter
sur une grande image, pas ceux de 4 milliards ou moins (https://github.com/ggml-org/llama.cpp/issues/21750). Atlas y conseille donc le 4B.
"""
import json
import re

from .resources import CATALOG
from .uncensored import budget

SMALL, MEDIUM, LARGE = NAMES = "qwen3-vl:2b-instruct", "qwen3-vl:4b-instruct", "qwen3-vl:8b-instruct"
OCR_MARK = "Texte lu dans l'image"          # écrit par files.extract quand l'OCR a trouvé du texte
NOT_SHOWN = ("Cette image ne t'est pas montrée : tu n'en connais que la description et le texte lu ci-dessous. "
             "Réponds à partir de ce texte et dis-le clairement.\n")

# Les modèles de vision sont petits : sans cette règle, le long mode d'emploi des fichiers les pousse à répondre par une page web.
RULE = """IMAGE JOINTE : tu vois réellement l'image du dernier message. Regarde-la et réponds à la question en français, avec des phrases simples.
Cite les objets, les couleurs et le texte visibles qui servent à la réponse. Si un détail est illisible ou incertain, dis-le, n'invente rien."""
MAKES_FILE = re.compile(r"(?i)\b(?:fichiers?|excel|xlsx|csv|word|docx|powerpoint|pptx|pdf|html|svg|mermaid|site|page web|code|script|graphiques?|tableaux?|"
                        r"cré[eé]\w*|génèr\w*|génér\w*|convert\w*|transform\w*|reprodui\w*|refai\w*)\b")


def wants_file(question):
    """La demande peut aboutir à un fichier, un tableau ou une page : le mode d'emploi des fichiers reste alors utile."""
    return bool(MAKES_FILE.search(question))


def recommend(hw, cpu_only=False):
    """Modèle de vision conseillé pour ce PC : {"name", "gb", "size"}."""
    room = budget(hw, cpu_only)
    nvidia = 0 if cpu_only else max((float(g.get("vram", 0) or 0) for g in hw.get("gpu") or []), default=0)
    name = LARGE if nvidia >= 10 else MEDIUM if room >= 4.5 else SMALL
    return {"name": name, "gb": CATALOG[name]["gb"], "size": CATALOG[name]["size"]}


def affordable(hw, free, cpu_only=False):
    """Pour une installation automatique : (modèle conseillé, "") ou (None, raison) si la mémoire ou le disque ne suffit pas."""
    row = recommend(hw, cpu_only)
    if budget(hw, cpu_only) < row["gb"]:
        return None, "Ce PC n'a pas assez de mémoire pour regarder des images."
    need = row["gb"] * 1.12 + 2
    if free < need:
        return None, f"Pas assez de place : il faut environ {need:.0f} Go libres en plus du reste."
    return row, ""


def pick(seeing, hw, cpu_only=False):
    """Modèle installé qui regarde l'image : le conseillé, sinon le plus léger (``seeing`` va du plus léger au plus lourd)."""
    best = recommend(hw, cpu_only)["name"]
    return best if best in seeing else seeing[0]


def about_image(role, metadata):
    """Réponse d'Atlas à un message avec image (v0.26.0) : une IA peut mal lire une image, donc rien n'en est retenu sans le clic
    « Retenir cette image ». Les messages écrits par la personne ne sont jamais concernés."""
    if role != "assistant":
        return False
    try:
        meta = metadata if isinstance(metadata, dict) else json.loads(metadata or "{}")
        return bool(meta.get("image") or meta.get("vision"))      # « vision » seul : conversations d'avant la 0.26.0
    except (ValueError, AttributeError):
        return False


def answer_without_eyes(offer):
    return (f"Je ne peux pas encore voir ton image : aucune des IA installées sur ce PC ne sait regarder une image.\n\n"
            f"Je peux installer **{offer['name']}** ({offer['size']}, gratuit). Il regarde l'image sur ton PC, sans rien envoyer sur Internet. "
            "Ensuite, je reprends ta question avec la même image.")
