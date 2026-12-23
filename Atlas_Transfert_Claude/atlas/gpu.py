"""v0.9.9 : choix de la carte graphique, réglages AMD (Vulkan / ROCm) et compatibilité PyTorch ROCm.

Trois usages :
- ``ollama_env`` : variables passées au moteur Ollama d'Atlas selon le choix enregistré dans gpu.json
  (carte précise, processeur seul, moteur AMD Vulkan ou ROCm, économie de mémoire) ;
- ``parse_devices`` / ``placement`` : ce qu'Ollama a réellement détecté (journal) et chargé (/api/ps),
  pour afficher « 100 % GPU » ou « modèle en partie sur le processeur » sans rien inventer ;
- ``amd_support`` / ``torch_profile`` : quelle version de PyTorch installer (CUDA, ROCm Windows, ROCm Linux
  ou CPU) et si l'entraînement LoRA peut utiliser la carte.

Sources (décembre 2026) : docs Ollama « Hardware support » (ROCm Windows = RX 7000 ; RX 6000 via Vulkan),
AMD « PyTorch on Windows 7.2.1 » (RX 7000 / 9000, Python 3.12), PyTorch ROCm Linux (RDNA 2 à RDNA 4).
"""
import json
import os
import re
from pathlib import Path

CONFIG = "gpu.json"
DEFAULT = {"device": "auto", "amd_backend": "auto", "memory_saver": False, "known": []}
BACKENDS = ("auto", "vulkan", "rocm")
LIBRARIES = ("CUDA", "ROCm", "Vulkan")
# Variables gérées par Atlas : retirées puis reposées à chaque démarrage du moteur, pour qu'un ancien choix ne reste pas.
MANAGED = ("CUDA_VISIBLE_DEVICES", "HIP_VISIBLE_DEVICES", "ROCR_VISIBLE_DEVICES", "GGML_VK_VISIBLE_DEVICES",
           "OLLAMA_VULKAN", "OLLAMA_FLASH_ATTENTION", "OLLAMA_KV_CACHE_TYPE")

# PyTorch ROCm. Windows : roues officielles AMD (Python 3.12 obligatoire, pilote Adrenalin 26.2.2 ou plus récent).
ROCM_WINDOWS_RELEASE = "7.2.1"
_W = f"https://repo.radeon.com/rocm/windows/rocm-rel-{ROCM_WINDOWS_RELEASE}/"
ROCM_WINDOWS_SDK = [_W + f"rocm_sdk_core-{ROCM_WINDOWS_RELEASE}-py3-none-win_amd64.whl",
                    _W + f"rocm_sdk_devel-{ROCM_WINDOWS_RELEASE}-py3-none-win_amd64.whl",
                    _W + f"rocm_sdk_libraries_custom-{ROCM_WINDOWS_RELEASE}-py3-none-win_amd64.whl",
                    _W + f"rocm-{ROCM_WINDOWS_RELEASE}.tar.gz"]
ROCM_WINDOWS_TORCH = [_W + f"torch-2.9.1%2Brocm{ROCM_WINDOWS_RELEASE}-cp312-cp312-win_amd64.whl",
                      _W + f"torchaudio-2.9.1%2Brocm{ROCM_WINDOWS_RELEASE}-cp312-cp312-win_amd64.whl",
                      _W + f"torchvision-0.24.1%2Brocm{ROCM_WINDOWS_RELEASE}-cp312-cp312-win_amd64.whl"]
ROCM_LINUX_INDEX = "https://download.pytorch.org/whl/rocm6.4"
AMD_ROCM_WINDOWS_DOC = "https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/install/installrad/windows/install-pytorch.html"


# ---------------------------------------------------------------------------- compatibilité AMD
def amd_generation(name):
    """Génération d'une carte AMD d'après son nom : rdna1 à rdna4, '' si inconnue."""
    low = str(name).lower()
    if "ai pro r9" in low:
        return "rdna4"
    m = re.search(r"\brx\s*(\d)\d{2,3}", low)
    if m:
        return {"5": "rdna1", "6": "rdna2", "7": "rdna3", "9": "rdna4"}.get(m.group(1), "")
    m = re.search(r"\bpro\s*w(\d)\d{3}", low) or re.search(r"\bw(\d)\d{3}\b", low)
    if m:
        return {"6": "rdna2", "7": "rdna3", "9": "rdna4"}.get(m.group(1), "")
    return ""


def _rdna2_top(name):
    """RX 6800 / 6800 XT / 6900 / 6950 (gfx1030) : prises en charge par ROCm Linux sans contournement."""
    m = re.search(r"\brx\s*6(\d)", str(name).lower())
    return bool(m and int(m.group(1)) >= 8) or bool(re.search(r"\bw6[89]\d{2}", str(name).lower()))


def amd_support(name, system=None):
    """Ce que la carte AMD permet sur ce système : moteur Ollama conseillé et entraînement PyTorch."""
    system = system or ("windows" if os.name == "nt" else "linux")
    gen = amd_generation(name)
    if system == "windows":
        ollama = "rocm" if gen == "rdna3" else "vulkan"
        torch = "windows" if gen in ("rdna3", "rdna4") else ""
    else:
        ollama = "rocm" if gen in ("rdna3", "rdna4") or (gen == "rdna2" and _rdna2_top(name)) else "vulkan"
        torch = "linux" if gen in ("rdna3", "rdna4") or (gen == "rdna2" and _rdna2_top(name)) else \
            "linux_override" if gen == "rdna2" else ""
    if torch == "windows":
        training = ("Entraînement possible sur la carte avec PyTorch ROCm pour Windows (AMD, préversion). "
                    "Officiellement validé sur RX 9070 / 9070 XT / 9060 XT / 7900 XTX ; les autres RX 7000 et 9000 "
                    "fonctionnent souvent mais sans garantie.")
    elif torch == "linux":
        training = "Entraînement possible sur la carte avec PyTorch ROCm (Linux)."
    elif torch == "linux_override":
        training = ("Entraînement possible sous Linux avec PyTorch ROCm en se faisant passer pour une RX 6800 "
                    "(HSA_OVERRIDE_GFX_VERSION=10.3.0, posé automatiquement par Atlas) ; non garanti.")
    elif system == "windows" and gen == "rdna2":
        training = ("Entraînement sur cette carte impossible sous Windows : PyTorch ROCm pour Windows ne gère que les "
                    "RX 7000 et 9000. Possible sous Linux (PyTorch ROCm reconnaît les RX 6800 et plus). "
                    "Sous Windows, l'entraînement se fait sur le processeur.")
    else:
        training = "Carte non reconnue par PyTorch ROCm : l'entraînement se fait sur le processeur."
    chat = ("Discussion : Ollama utilise ROCm (moteur AMD) sur cette carte." if ollama == "rocm" else
            "Discussion : Ollama utilise Vulkan sur cette carte (ROCm d'Ollama ne la gère pas sur ce système).")
    return {"generation": gen, "ollama": ollama, "torch": torch, "training": training, "chat": chat,
            "override": "10.3.0" if torch == "linux_override" else ""}


def trainable_amd(hw, system=None):
    """Cartes AMD de hw['gpu_other'] utilisables par PyTorch ROCm sur ce système, numérotées comme PyTorch (ordre)."""
    rows = [g for g in hw.get("gpu_other", []) if g.get("vendor") == "amd"
            and (g.get("support") if g.get("support") and system is None else amd_support(g.get("name", ""), system))["torch"]]
    return [{**g, "index": i, "free": g.get("free", g.get("vram", 0)), "backend": "rocm"} for i, g in enumerate(rows)]


def torch_profile(hw, system=None):
    """Version de PyTorch à installer : cuda (NVIDIA), rocm-win, rocm (Linux) ou cpu."""
    if hw.get("gpu"):
        return "cuda"
    cards = trainable_amd(hw, system)
    system = system or ("windows" if os.name == "nt" else "linux")
    if cards:
        return "rocm-win" if system == "windows" else "rocm"
    return "cpu"


# ---------------------------------------------------------------------------- choix enregistré
def load(path):
    try:
        data = json.loads((Path(path) / CONFIG).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    cfg = {**DEFAULT, **{k: v for k, v in data.items() if k in DEFAULT}}
    if not valid_device(cfg["device"]):
        cfg["device"] = "auto"
    if cfg["amd_backend"] not in BACKENDS:
        cfg["amd_backend"] = "auto"
    cfg["memory_saver"] = cfg["memory_saver"] is True
    cfg["known"] = [d for d in cfg["known"] if isinstance(d, dict)][:16] if isinstance(cfg["known"], list) else []
    return cfg


def save(path, cfg):
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    tmp = path / (CONFIG + ".tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path / CONFIG)


def valid_device(device):
    return device in ("auto", "cpu") or bool(re.fullmatch(r"(CUDA|ROCm|Vulkan):[0-9]{1,2}", str(device)))


def configure(path, data):
    """Valide et enregistre le choix venu de l'interface. Renvoie la configuration complète."""
    cfg = load(path)
    device = str(data.get("device", cfg["device"]))
    backend = str(data.get("amd_backend", cfg["amd_backend"]))
    if not valid_device(device):
        raise ValueError("Choisis Automatique, Processeur seul ou une carte détectée.")
    if backend not in BACKENDS:
        raise ValueError("Moteur AMD : auto, vulkan ou rocm.")
    cfg.update(device=device, amd_backend=backend, memory_saver=data.get("memory_saver", cfg["memory_saver"]) is True)
    save(path, cfg)
    return cfg


def ollama_env(cfg):
    """Variables d'environnement du moteur Ollama pour ce choix (en plus de l'environnement du système)."""
    env = {}
    device = cfg.get("device", "auto")
    if device == "cpu":
        env.update(CUDA_VISIBLE_DEVICES="-1", HIP_VISIBLE_DEVICES="-1", ROCR_VISIBLE_DEVICES="-1",
                   GGML_VK_VISIBLE_DEVICES="-1", OLLAMA_VULKAN="0")
    elif device != "auto":
        library, index = device.split(":", 1)
        if library == "CUDA":
            env.update(CUDA_VISIBLE_DEVICES=index, HIP_VISIBLE_DEVICES="-1", ROCR_VISIBLE_DEVICES="-1", OLLAMA_VULKAN="0")
        elif library == "ROCm":
            env.update(HIP_VISIBLE_DEVICES=index, CUDA_VISIBLE_DEVICES="-1", OLLAMA_VULKAN="0")
        else:
            env.update(GGML_VK_VISIBLE_DEVICES=index, OLLAMA_VULKAN="1", CUDA_VISIBLE_DEVICES="-1",
                       HIP_VISIBLE_DEVICES="-1", ROCR_VISIBLE_DEVICES="-1")
    else:
        backend = cfg.get("amd_backend", "auto")
        # Vulkan est actif par défaut dans les Ollama récents ; « 1 » l'active aussi dans les versions où il était optionnel.
        env["OLLAMA_VULKAN"] = "0" if backend == "rocm" else "1"
        if backend == "vulkan":
            env.update(HIP_VISIBLE_DEVICES="-1", ROCR_VISIBLE_DEVICES="-1")
    if cfg.get("memory_saver"):
        # Attention optimisée + cache de contexte en 8 bits : environ moitié moins de VRAM pour le contexte.
        env.update(OLLAMA_FLASH_ATTENTION="1", OLLAMA_KV_CACHE_TYPE="q8_0")
    return env


def apply(base_env, cfg):
    """Environnement complet du moteur : celui du système, sans les anciennes variables gérées, plus le choix."""
    env = dict(base_env)
    if cfg.get("device", "auto") != "auto" or cfg.get("amd_backend", "auto") != "auto":
        for k in MANAGED:
            env.pop(k, None)
    env.update(ollama_env(cfg))
    return env


# ---------------------------------------------------------------------------- ce qu'Ollama a vraiment fait
_PAIR = re.compile(r'([A-Za-z_]+)=("(?:[^"\\]|\\.)*"|\S*)')


def _fields(line):
    out = {}
    for k, v in _PAIR.findall(line):
        out[k] = v[1:-1].replace('\\"', '"') if v.startswith('"') else v
    return out


def parse_devices(text):
    """Cartes annoncées par Ollama dans son journal (lignes « inference compute ») lors de son dernier démarrage."""
    lines = str(text).splitlines()
    start = 0
    for i, line in enumerate(lines):
        if "Listening on" in line or 'msg="server config"' in line:
            start = i
    rows = []
    for line in lines[start:]:
        if 'msg="inference compute"' not in line:
            continue
        f = _fields(line)
        lib = f.get("library", "")
        if lib.lower() == "cpu" or lib not in LIBRARIES:
            continue
        fid = f.get("filter_id") or f.get("id", "")
        rows.append({"key": f"{lib}:{fid}" if fid.isdigit() else "", "library": lib, "filter_id": fid,
                     "name": f.get("name", ""), "description": f.get("description", "") or f.get("name", ""),
                     "type": f.get("type", ""), "total": f.get("total", ""), "available": f.get("available", ""),
                     "pci_id": f.get("pci_id", "")})
    return rows


def read_log_devices(path, limit=262144):
    try:
        with (Path(path) / "ollama.log").open("rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - limit))
            return parse_devices(f.read().decode("utf-8", "replace"))
    except OSError:
        return []


def remember(cfg, devices):
    """Garde la liste des cartes vues (une carte masquée par le choix actuel reste proposée)."""
    known = {d.get("key"): d for d in cfg.get("known", []) if d.get("key")}
    for d in devices:
        if d.get("key"):
            known[d["key"]] = d
    cfg["known"] = list(known.values())[:16]
    return cfg


def placement(ps):
    """Répartition GPU / processeur des modèles chargés, d'après la réponse de /api/ps."""
    rows = []
    for m in (ps or {}).get("models", []):
        size = int(m.get("size", 0) or 0)
        vram = int(m.get("size_vram", 0) or 0)
        pct = round(vram * 100 / size) if size else 0
        if pct >= 99:
            text = "100 % GPU"
        elif pct <= 0:
            text = "100 % processeur"
        else:
            text = f"{pct} % GPU / {100 - pct} % processeur (modèle trop gros pour la VRAM : plus lent)"
        rows.append({"name": m.get("name", ""), "size_gb": round(size / 1e9, 1), "vram_gb": round(vram / 1e9, 1),
                     "gpu_pct": pct, "text": text, "context": m.get("context_length")})
    return rows
