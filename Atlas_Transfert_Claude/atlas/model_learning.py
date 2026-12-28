"""Compatibilité affichée avec la méthode réelle d'entraînement GGUF par morceaux.

Ne déduit jamais la compatibilité d'un nom commercial. Le fichier installé doit
être lisible et reconnu par les mêmes contrôles que le vrai cycle. Aucune
écriture, aucun téléchargement, aucun chargement du modèle en mémoire.
"""
import re
from pathlib import Path

from . import greffe, morceaux
from .brain import neural_python
from .brain_config import free_disk


def result(state, detail):
    labels = {
        "compatible": "Apprentissage neuronal compatible",
        "conditional": "Apprentissage neuronal sous conditions",
        "unsupported": "Mémoire uniquement (méthode actuelle)",
        "unknown": "Compatibilité à vérifier",
    }
    return {"state": state, "label": labels[state], "detail": detail,
            "modifiable": True if state in ("compatible", "conditional") else False if state == "unsupported" else None}


def preview():
    return result("unknown", "Après installation, Atlas vérifie le véritable fichier, son architecture et sa compression.")


def constraints(shape, hw, root, runtime, disk_gib=None):
    """Les mêmes limites que le choix « morceau par morceau » dans Evolution."""
    reasons = []
    if not runtime:
        reasons.append("Environnement neuronal non installé.")
    need = morceaux.need_gb(shape, 1, 2) / .75
    free = float(hw.get("ram_free", 0) or 0)
    if not free:
        reasons.append("Mémoire libre non mesurée.")
    elif free < need:
        reasons.append(f"{free:.0f} Go de mémoire libre ; il en faut environ {need:.0f} pour cette IA. Ferme des applications.")
    size = shape["octets"] / 1024**3
    if (free_disk(root) if disk_gib is None else disk_gib) < 2 * size + 2:
        reasons.append(f"Il faut environ {2*size+2:.0f} Go libres sur le disque pour fabriquer la version qui a appris.")
    return reasons


def installed(name, modelfile, capabilities, second, hw, root, runtime=None):
    if second:
        return result("unsupported", "Le moteur llama.cpp n'est pas encore relié à l'entraînement par morceaux d'Ollama.")
    if "embedding" in capabilities or "vision" in capabilities:
        return result("unsupported", "Atlas n'entraîne pas encore les modèles d'embeddings ou de vision par cette méthode.")
    if ":rev-" in name:
        return result("unknown", "Version déjà apprise : le prochain cycle vérifie son modèle d'origine et sa révision.")
    m = re.search(r"^FROM (.+)$", modelfile or "", re.M)
    path = Path(m[1].strip().strip('"')) if m else None
    if path is None or not re.fullmatch(r"sha256-[0-9a-f]{64}", path.name):
        return result("unknown", "Ollama ne fournit pas un fichier de poids identifié que cette méthode peut relire.")
    try:
        # greffe.facts met les contrôles du fichier en cache par taille et date.
        reason, shape = greffe.facts(path)
        if reason:
            return result("unknown" if "illisible" in reason else "unsupported", reason)
        reasons = constraints(shape, hw, root, neural_python().is_file() if runtime is None else runtime)
    except (OSError, ValueError, KeyError, TypeError, IndexError, OverflowError) as exc:
        return result("unknown", "Vérification du fichier impossible : " + str(exc)[:160])
    if reasons:
        return result("conditional", " ".join(reasons))
    return result("compatible", "Format vérifié. Un cycle LoRA par morceaux est envisageable sur ce PC ; exemples validés et examen restent nécessaires. Le fichier original est conservé.")
