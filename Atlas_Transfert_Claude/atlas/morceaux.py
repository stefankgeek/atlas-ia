"""Entraîner une grande IA sans grosse carte (v0.63.0) : le fichier de l'IA est lu morceau par morceau, depuis le SSD.

L'IA que tu utilises est un fichier GGUF déjà sur ce PC. Rien d'autre n'est téléchargé. Le calcul se fait en deux temps :

1. les exemples traversent les premières couches. Chaque couche est lue une seule fois, sert à tous les exemples, puis quitte la mémoire ;
2. les dernières couches restent en mémoire et apprennent. Leurs poids ne bougent pas : de petites matrices (LoRA) apprennent à côté.

Le nombre de couches qui apprennent vient de la mémoire libre et de la vitesse mesurées pendant la séance, jamais d'une liste de matériel.
Une carte NVIDIA (ou AMD sous Linux) fait les calculs si PyTorch la voit, sinon c'est le processeur.

``graft`` fabrique ensuite un fichier GGUF complet avec ce qui a été appris : Ollama le fait répondre aussi vite que l'original, sur
n'importe quelle carte. Le fichier d'origine n'est jamais modifié.

Ce fichier s'exécute avec l'environnement neuronal (PyTorch) : ``python -m atlas.morceaux train|graft --spec fichier.json``.
"""
import argparse
import json
import math
import os
import random
import re
import struct
import subprocess
import sys
import time
from pathlib import Path

from . import gguf_file, temoins
from .worker import secure_write

ARCHS = ("qwen3", "qwen3moe", "qwen2")      # architectures que ce calcul reproduit exactement ; les autres sont refusées
GIB = 1024 ** 3
RANK, ALPHA = 8, 16
GUARDS, KEEP = 2, 1.0       # questions témoins par étape, et leur poids face aux leçons
PASSES, LONGEST, PATIENCE = 15, 10, 2        # passages visés sur les exemples, étapes au plus (fois le minimum choisi), contrôles sans progrès avant de s'arrêter
F32, F16, Q4_0, Q8_0, Q4_K, Q5_K, Q6_K, BF16 = 0, 1, 2, 8, 12, 14 - 1, 14, 30
# type : (octets par bloc, nombres par bloc)
BLOCKS = {F32: (4, 1), F16: (2, 1), BF16: (2, 1), Q4_0: (18, 32), Q8_0: (34, 32), Q4_K: (144, 256), Q5_K: (176, 256), Q6_K: (210, 256)}
SPLIT = r"(?i:'s|'t|'re|'ve|'m|'ll|'d)|[^\r\n\p{L}\p{N}]?\p{L}+|\p{N}| ?[^\s\p{L}\p{N}]+[\r\n]*|\s*[\r\n]+|\s+(?!\S)|\s+"


def why_not(path):
    """Phrase qui dit pourquoi ce fichier ne peut pas apprendre ainsi, ou "" si tout va bien. N'a pas besoin de PyTorch."""
    try:
        settings, tensors, _, _ = gguf_file.layout(path)
    except (OSError, ValueError) as exc:
        return "Le fichier de cette IA est illisible : " + str(exc)[:120]
    if settings.get("general.architecture") not in ARCHS or settings.get("tokenizer.ggml.pre") != "qwen2":
        return "Cette méthode prend en charge certains modèles de la famille Qwen (Qwen2, Qwen3 et Qwen3 MoE) ; ce fichier ne correspond pas."
    if any(kind not in BLOCKS for _, kind, _, _ in tensors.values()):
        return "La compression de cette IA n'est pas encore lisible par l'entraînement."
    if any(k.startswith(settings["general.architecture"] + ".rope.scaling") for k in settings):
        return "Cette IA étire son contexte d'une façon que l'entraînement ne reproduit pas."
    return ""


def shape_of(path):
    """Mesures du fichier utiles au choix : nombre de couches, plus gros morceau, tête de sortie (en nombres)."""
    settings, tensors, _, _ = gguf_file.layout(path)
    layers = int(settings[settings["general.architecture"] + ".block_count"])
    sizes = [0] * layers
    experts = 0
    for name, (dims, _, _, octets) in tensors.items():
        m = re.match(r"blk\.(\d+)\.(.+)", name)
        if m and int(m[1]) < layers:
            if "_exps" in m[2]:
                experts = max(experts, octets * 3)      # les experts restent compressés en mémoire
            else:
                sizes[int(m[1])] += math.prod(dims)
    head = tensors.get("output.weight") or tensors["token_embd.weight"]
    return {"couches": layers, "couche": max(sizes), "experts": experts, "tete": math.prod(head[0]), "octets": sum(t[3] for t in tensors.values())}


def need_gb(shape, layers=1, octets=4):
    """Mémoire vive nécessaire (Go) pour faire apprendre ``layers`` couches : elles, une couche de passage, la tête, les calculs en cours et 1 Go de marge."""
    return ((layers + 1) * (shape["couche"] * octets + shape["experts"]) + shape["tete"] * octets) / GIB + 1 + .15 * layers


# ------------------------------------------------------------------ lire les poids
def decode(torch, raw, kind, dims):
    """Tableau de nombres à virgule à partir des octets compressés. ``dims`` est dans l'ordre du fichier (la ligne d'abord)."""
    shape = [int(d) for d in reversed(dims)]
    if kind == F32:
        return raw.view(torch.float32).reshape(shape)
    if kind == F16:
        return raw.view(torch.float16).float().reshape(shape)
    if kind == BF16:
        return raw.view(torch.bfloat16).float().reshape(shape)
    octets, count = BLOCKS[kind]
    b = raw.reshape(-1, octets)
    n = b.shape[0]
    half = lambda t: t.contiguous().view(torch.float16).float()
    nibbles = lambda t, width: torch.stack((t.reshape(n, -1, width) & 15, t.reshape(n, -1, width) >> 4), 2).reshape(n, -1, width)
    if kind == Q8_0:
        return (half(b[:, :2]) * b[:, 2:].contiguous().view(torch.int8).float()).reshape(shape)
    if kind == Q4_0:
        return (half(b[:, :2]) * (nibbles(b[:, 2:], 16).reshape(n, 32).float() - 8)).reshape(shape)
    if kind == Q6_K:
        low = nibbles(b[:, :128], 64).reshape(n, -1, 32)
        two = b[:, 128:192].reshape(n, -1, 1, 32)
        high = torch.cat([(two >> s) & 3 for s in (0, 2, 4, 6)], 2).reshape(n, -1, 32)
        q = (low | (high << 4)).to(torch.int8).float() - 32
        scale = b[:, 192:208].contiguous().view(torch.int8).float()
        return (q.reshape(n, 16, 16) * scale[:, :, None] * half(b[:, 208:210])[:, :, None]).reshape(shape)
    d, least, sm = half(b[:, :2]), half(b[:, 2:4]), b[:, 4:16].reshape(n, 3, 4)
    a, m, mix = sm[:, 0], sm[:, 1], sm[:, 2]
    scales = torch.cat((a & 63, (mix & 15) | ((a >> 2) & 48)), 1).float()
    mins = torch.cat((m & 63, (mix >> 4) | ((m >> 2) & 48)), 1).float()
    if kind == Q4_K:
        q = nibbles(b[:, 16:], 32)
    else:
        high = b[:, 16:48].reshape(n, 1, 32)
        q = nibbles(b[:, 48:], 32) | (torch.cat([(high >> s) & 1 for s in range(8)], 1) << 4)
    return (q.float() * (scales * d)[:, :, None] - (mins * least)[:, :, None]).reshape(shape)


class File:
    """Le fichier GGUF d'une IA, lu par morceaux."""
    def __init__(self, torch, path):
        self.torch, self.path = torch, Path(path)
        self.settings, self.tensors, _, _ = gguf_file.layout(path)
        self.arch = self.settings["general.architecture"]
        self.stream = open(path, "rb")
        g = lambda key, default=None: self.settings.get(f"{self.arch}.{key}", default)
        self.layers, self.width, self.heads = int(g("block_count")), int(g("embedding_length")), int(g("attention.head_count"))
        self.kv, self.eps, self.base = int(g("attention.head_count_kv", self.heads)), float(g("attention.layer_norm_rms_epsilon", 1e-6)), float(g("rope.freq_base", 1e6))
        self.size = int(g("attention.key_length", self.width // self.heads))
        self.top = int(g("expert_used_count", 0) or 0)

    def raw(self, name, begin=0, count=None):
        dims, kind, at, octets = self.tensors[name]
        self.stream.seek(at + begin)
        size = math.prod(dims) // BLOCKS[kind][1] * BLOCKS[kind][0] if count is None else count
        return self.torch.frombuffer(bytearray(self.stream.read(size)), dtype=self.torch.uint8)

    def tensor(self, name, dtype=None, device="cpu"):
        """Le tableau entier, ouvert par tranches : la mémoire ne monte jamais plus haut que le résultat."""
        dims, kind, _, _ = self.tensors[name]
        dtype = dtype or self.torch.float32
        if len(dims) != 2 or math.prod(dims) < 1 << 23:
            return decode(self.torch, self.raw(name).to(device), kind, dims).to(dtype)
        out, step = self.torch.empty(int(dims[1]), int(dims[0]), dtype=dtype, device=device), max(1, (1 << 22) // dims[0])
        line = dims[0] // BLOCKS[kind][1] * BLOCKS[kind][0]
        for i in range(0, dims[1], step):
            n = min(step, dims[1] - i)
            out[i:i + n] = decode(self.torch, self.raw(name, i * line, n * line).to(device), kind, (dims[0], n)).to(dtype)
        return out

    def rows(self, name, ids):
        """Quelques lignes d'une grande table (les mots), sans la lire en entier."""
        dims, kind, _, _ = self.tensors[name]
        line = dims[0] // BLOCKS[kind][1] * BLOCKS[kind][0]
        return self.torch.stack([decode(self.torch, self.raw(name, i * line, line), kind, dims[:1]) for i in ids])

    def close(self):
        self.stream.close()


# ------------------------------------------------------------------ calculer
class Layer:
    """Une couche de l'IA : attention, puis réseau (dense ou experts). ``lora`` : {"q": (A, B), "v": (A, B)}."""
    def __init__(self, file, index, dtype, device):
        self.f, self.torch, self.device, self.dtype = file, file.torch, device, dtype
        pre, self.w, self.experts = f"blk.{index}.", {}, {}
        for name in file.tensors:
            if name.startswith(pre):
                key = name[len(pre):]
                if "_exps" in key:                      # compressés : seuls les experts choisis sont ouverts, au moment de servir
                    dims, kind, _, _ = file.tensors[name]
                    self.experts[key.split("_exps")[0]] = (file.raw(name).to(device).reshape(dims[2], -1), kind, dims[:2])
                else:
                    self.w[key] = file.tensor(name, dtype, device)
        self.lora = {}

    def _norm(self, x, name):
        x32 = x.float()
        return (x32 * self.torch.rsqrt(x32.pow(2).mean(-1, keepdim=True) + self.f.eps)).to(x.dtype) * self.w[name]

    def _line(self, x, name, short=None):
        F = self.torch.nn.functional
        y = F.linear(x, self.w[name + ".weight"], self.w.get(name + ".bias"))
        if short in self.lora:
            a, b, scale = self.lora[short]
            y = y + F.linear(F.linear(x.float(), a), b).to(y.dtype) * scale
        return y

    def _mixture(self, x):
        torch, F = self.torch, self.torch.nn.functional
        chances = F.linear(x, self.w["ffn_gate_inp.weight"]).float().softmax(-1)
        weight, chosen = chances.topk(self.f.top, -1)
        weight = (weight / weight.sum(-1, keepdim=True)).to(x.dtype)
        out = torch.zeros_like(x)
        for e in chosen.unique().tolist():
            line, place = (chosen == e).nonzero(as_tuple=True)
            open_ = lambda n: decode(torch, self.experts[n][0][e], self.experts[n][1], self.experts[n][2]).to(x.dtype)
            part = x[line]
            y = F.linear(F.silu(F.linear(part, open_("ffn_gate"))) * F.linear(part, open_("ffn_up")), open_("ffn_down"))
            out = out.index_add(0, line, y * weight[line, place, None])
        return out

    def __call__(self, h, cos, sin):
        torch, F, f = self.torch, self.torch.nn.functional, self.f
        n, x = h.shape[0], self._norm(h, "attn_norm.weight")
        q = self._line(x, "attn_q", "q").view(n, f.heads, f.size)
        k = self._line(x, "attn_k").view(n, f.kv, f.size)
        v = self._line(x, "attn_v", "v").view(n, f.kv, f.size).transpose(0, 1)
        if "attn_q_norm.weight" in self.w:
            q, k = self._norm(q, "attn_q_norm.weight"), self._norm(k, "attn_k_norm.weight")
        half = lambda t: torch.cat((-t[..., f.size // 2:], t[..., :f.size // 2]), -1)
        turn = lambda t: t * cos[:n].to(t.dtype) + half(t) * sin[:n].to(t.dtype)
        q, k = turn(q.transpose(0, 1)), turn(k.transpose(0, 1))
        if f.kv != f.heads:
            k, v = k.repeat_interleave(f.heads // f.kv, 0), v.repeat_interleave(f.heads // f.kv, 0)
        y = F.scaled_dot_product_attention(q[None], k[None], v[None], is_causal=True)[0].transpose(0, 1).reshape(n, -1)
        h = h + self._line(y, "attn_output")
        x = self._norm(h, "ffn_norm.weight")
        if self.experts:
            return h + self._mixture(x)
        return h + self._line(F.silu(self._line(x, "ffn_gate")) * self._line(x, "ffn_up"), "ffn_down")


def angles(torch, file, length, device):
    speed = 1.0 / file.base ** (torch.arange(0, file.size, 2, dtype=torch.float64) / file.size)
    a = torch.outer(torch.arange(length, dtype=torch.float64), speed).float()
    a = torch.cat((a, a), -1).to(device)
    return a.cos(), a.sin()


def tokenizer(settings):
    """Le découpage en mots de l'IA, tel qu'il est rangé dans son fichier."""
    from tokenizers import AddedToken, Regex, Tokenizer, decoders, models, normalizers, pre_tokenizers
    words, kinds = settings["tokenizer.ggml.tokens"], settings["tokenizer.ggml.token_type"]
    tok = Tokenizer(models.BPE(vocab={w: i for i, w in enumerate(words)}, merges=[tuple(m.split(" ", 1)) for m in settings["tokenizer.ggml.merges"]]))
    tok.normalizer = normalizers.NFC()
    tok.pre_tokenizer = pre_tokenizers.Sequence([pre_tokenizers.Split(Regex(SPLIT), "isolated"), pre_tokenizers.ByteLevel(add_prefix_space=False, use_regex=False)])
    tok.decoder = decoders.ByteLevel()
    tok.add_special_tokens([AddedToken(w, special=True, normalized=False) for w, k in zip(words, kinds) if k == 3])
    tok.add_tokens([AddedToken(w, normalized=False) for w, k in zip(words, kinds) if k == 4])
    return tok


def talk(system, question):
    """La conversation telle que l'IA la reçoit, réflexion éteinte."""
    return f"<|im_start|>system\n{system}<|im_end|>\n<|im_start|>user\n{question}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"


def examples(tok, rows, system, longest):
    """[(mots, nombre de mots de la réponse)] ; un exemple trop long est laissé de côté, jamais coupé."""
    out = []
    for r in rows:
        a, b = tok.encode(talk(system, r["question"]), add_special_tokens=False).ids, tok.encode(r["answer"] + "<|im_end|>", add_special_tokens=False).ids
        if b and len(a) + len(b) <= longest:
            out.append((a + b, len(b)))
    return out


# Essai des deux formats dans un programme à part : une multiplication, puis un aller-retour comme pendant l'apprentissage.
SPEED = """
import sys, time, torch
torch.set_num_threads(int(sys.argv[1]))
spent = []
for kind in (torch.float32, torch.bfloat16):
    a, b = torch.ones(256, 1024, dtype=kind), torch.ones(1024, 1024, dtype=kind)
    a @ b
    t = time.perf_counter()
    for _ in range(4):
        a @ b
    spent.append(time.perf_counter() - t)
F = torch.nn.functional
for n, width in ((1, 32), (40, 32), (200, 1024)):
    x, w = torch.ones(n, width, dtype=torch.bfloat16, requires_grad=True), torch.ones(width, width, dtype=torch.bfloat16)
    y = F.linear(x, w)[None, None]
    F.scaled_dot_product_attention(y, y, y, is_causal=True).float().sum().backward()
print("court" if spent[1] < spent[0] * .8 else "long")
"""


def best_type(torch, device):
    """Le format de calcul le plus rapide ici, essayé pour de vrai. Sur une carte, le format court est toujours soutenu.

    Sur certains processeurs, le format court arrête net le programme (« instruction illégale », vu sous Windows avec un Xeon 8573C).
    Aucune exception ne peut l'éviter : l'essai se fait donc dans un programme à part, et le moindre échec garde le format long.
    """
    if device != "cpu":
        return torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    try:
        r = subprocess.run([sys.executable, "-c", SPEED, str(torch.get_num_threads())], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        short = r.returncode == 0 and r.stdout.strip() == "court"
    except (OSError, subprocess.SubprocessError):
        short = False
    return torch.bfloat16 if short else torch.float32


def free_memory(torch, device):
    if device != "cpu":
        return torch.cuda.mem_get_info(int(device.split(":")[1]))[0]
    try:
        import psutil
        return psutil.virtual_memory().available
    except ImportError:
        pass
    from .resources import hardware
    return float(hardware().get("ram_free", 0) or 0) * GIB


def say(text):
    print(text, flush=True)


# ------------------------------------------------------------------ apprendre
def load_adapter(torch, folder, device):
    """{couche: {"q": (A, B, échelle), "v": …}} depuis un adaptateur enregistré par Atlas ou par PEFT."""
    from safetensors.torch import load_file
    cfg = json.loads((Path(folder) / "adapter_config.json").read_text(encoding="utf-8"))
    scale, found = cfg["lora_alpha"] / cfg["r"], {}
    for name, t in load_file(str(Path(folder) / "adapter_model.safetensors")).items():
        m = re.search(r"layers\.(\d+)\.self_attn\.([qv])_proj\.lora_([AB])\.(?:default\.)?weight$", name)
        if not m:
            raise RuntimeError("Adaptateur d'un autre genre : " + name[:80])
        found.setdefault(int(m[1]), {}).setdefault(m[2], {})[m[3]] = t.float().to(device)
    return {i: {k: (p["A"], p["B"], scale) for k, p in row.items()} for i, row in found.items()}


def save_adapter(torch, folder, lora):
    from safetensors.torch import save_file
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    rows = {}
    for i, row in lora.items():
        for short, (a, b, _) in row.items():
            for letter, t in (("A", a), ("B", b)):
                rows[f"base_model.model.model.layers.{i}.self_attn.{short}_proj.lora_{letter}.weight"] = t.detach().float().cpu().contiguous()
    save_file(rows, str(folder / "adapter_model.safetensors"))
    (folder / "adapter_config.json").write_text(json.dumps({"peft_type": "LORA", "task_type": "CAUSAL_LM", "r": RANK, "lora_alpha": ALPHA, "lora_dropout": 0.0, "bias": "none",
                                                            "target_modules": ["q_proj", "v_proj"], "layers_to_transform": sorted(lora), "inference_mode": True}, indent=1), encoding="utf-8")


def train(spec):
    import torch
    begin = time.time()
    device = "cpu"
    if spec.get("device") != "cpu" and torch.cuda.is_available():
        device = f"cuda:{max(range(torch.cuda.device_count()), key=lambda i: torch.cuda.mem_get_info(i)[0])}"
    if spec.get("threads"):
        torch.set_num_threads(int(spec["threads"]))
    torch.manual_seed(int(spec.get("seed", 734)))
    rnd = random.Random(int(spec.get("seed", 734)))
    reason = why_not(spec["gguf"])
    if reason:
        raise RuntimeError(reason)
    file, dtype = File(torch, spec["gguf"]), best_type(torch, device)
    size, shape = 4 if dtype == torch.float32 else 2, shape_of(spec["gguf"])
    room = free_memory(torch, device) * .75
    if device != "cpu" and need_gb(shape, 1, size) * GIB > room:                # la carte est trop petite pour une couche : le processeur s'en charge
        device, dtype = "cpu", best_type(torch, "cpu")
        size, room = 4 if dtype == torch.float32 else 2, free_memory(torch, "cpu") * .75
    if need_gb(shape, 1, size) * GIB > room:
        raise RuntimeError(f"Mémoire libre insuffisante : il faut environ {need_gb(shape, 1, size) / .75:.0f} Go libres. Ferme des applications, ou choisis une IA plus petite.")
    tok, longest, steps, accum = tokenizer(file.settings), int(spec["max_length"]), int(spec["steps"]), 4
    learn = examples(tok, spec["train"], spec["system"], longest)
    valid = examples(tok, spec["valid"], spec["system"], longest)
    if len(learn) < spec.get("min_train", 20) or len(valid) < spec.get("min_valid", 5):
        raise RuntimeError(f"Exemples assez courts insuffisants : {len(learn)} pour apprendre, {len(valid)} pour vérifier.")
    # Seuls les exemples qui serviront vraiment traversent les couches, et leurs résultats tiennent dans un cinquième de la mémoire libre.
    keep = 0
    while keep < len(learn) and keep < steps * accum and sum(len(x[0]) for x in [*valid, *learn[:keep + 1]]) * file.width * 2 < free_memory(torch, "cpu") * .2:
        keep += 1
    learn = learn[-keep:] if keep else []
    if len(learn) < spec.get("min_train", 20):
        raise RuntimeError("Mémoire libre insuffisante pour garder les exemples.")
    count, stop = len(learn), len(learn) + len(valid)
    guard = examples(tok, [{"question": q, "answer": a} for q, a in temoins.WITNESS], spec["system"], longest)
    batch, held = learn + valid + guard, stop + max(0, len(guard) - temoins.HOLD)       # ... | témoins appris | témoins qui mesurent l'écart
    tokens = sum(len(x[0]) for x in batch)
    parent = load_adapter(torch, spec["parent_adapter"], device) if spec.get("parent_adapter") else {}
    say(f"{shape['couches']} couches à lire, {count} exemples pour apprendre, {len(valid)} pour vérifier. Calcul sur {'la carte graphique' if device != 'cpu' else 'le processeur'}, nombres de {size * 8} bits.")
    cos, sin = angles(torch, file, longest, device)
    ids = sorted({i for x in batch for i in x[0]})
    table = dict(zip(ids, file.rows("token_embd.weight", ids)))
    states = [torch.stack([table[i] for i in x[0]]).to(torch.bfloat16) for x in batch]
    del table
    hours = float(spec.get("hours", 3))
    learning, rates, longest_run = 1, [], steps * LONGEST
    index = 0
    with torch.no_grad():
        while index < file.layers - learning:
            t = time.perf_counter()
            layer = Layer(file, index, dtype, device)
            read = time.perf_counter() - t
            layer.lora = parent.get(index, {})
            t = time.perf_counter()
            for j, h in enumerate(states):
                states[j] = layer(h.to(device, dtype), cos, sin).to("cpu", torch.bfloat16)
            rates.append((time.perf_counter() - t) / tokens)
            index += 1
            del layer
            if index == min(2, file.layers - 1):
                # Combien de couches peuvent apprendre ? Autant que la mémoire libre et le temps accordé le permettent, au vu des deux premières.
                # D'abord assez de passages pour retenir vraiment ; sur un PC trop lent, moins de passages plutôt qu'une ou deux couches seulement.
                goal, plan = max(1, file.layers // 3), max(steps, min(longest_run, PASSES * math.ceil(count / accum)))
                while True:
                    each = rates[-1] * 3.2 * plan * (accum + GUARDS) * sum(len(x[0]) for x in learn) / count
                    fit = [k for k in range(1, goal + 1) if need_gb(shape, k, size) * GIB <= room and each * k <= hours * 3600]
                    learning = max(fit, default=1)
                    if plan <= steps or learning >= min(8, goal) or need_gb(shape, learning + 1, size) * GIB > room:
                        break
                    plan = max(steps, plan // 2)
                left = (rates[-1] * tokens + read) * (file.layers - learning - index) + each * learning
                say(f"{learning} couche(s) vont apprendre. Durée prévue d'après la vitesse mesurée : jusqu'à {max(1, round(left / 60))} minutes.")
            say(f"Couche {index}/{file.layers} lue et appliquée")
            if index == file.layers - learning:         # la mémoire a pu se remplir entre-temps : moins de couches, plutôt qu'un PC bloqué
                now = free_memory(torch, device) * .75
                while learning > 1 and need_gb(shape, learning, size) * GIB > now:
                    learning -= 1
    tail = [Layer(file, i, dtype, device) for i in range(index, file.layers)]
    final, head = file.tensor("output_norm.weight", dtype, device), file.tensor("output.weight" if "output.weight" in file.tensors else "token_embd.weight", dtype, device)
    params, lora = [], {}
    for i, layer in zip(range(index, file.layers), tail):
        row = {}
        for short in "qv":
            if i in parent:
                a, b, scale = parent[i][short]
                b = b * scale * RANK / ALPHA
            else:
                out, inside = layer.w[f"attn_{short}.weight"].shape
                a, b = torch.empty(RANK, inside, device=device), torch.zeros(out, RANK, device=device)
                torch.nn.init.kaiming_uniform_(a, a=math.sqrt(5))
            a, b = a.clone().requires_grad_(True), b.clone().requires_grad_(True)
            params += [a, b]
            row[short] = (a, b, ALPHA / RANK)
        layer.lora = lora[i] = row
    F = torch.nn.functional

    def scores(j):
        """Notes données à chaque mot possible, pour chaque mot de la réponse."""
        h, n = states[j].to(device, dtype), batch[j][1]
        for layer in tail:
            h = layer(h, cos, sin)
        h = h[-n - 1:-1]
        x = h.float()
        x = (x * torch.rsqrt(x.pow(2).mean(-1, keepdim=True) + file.eps)).to(dtype) * final
        return F.linear(x, head).float()

    def loss_of(j):
        words, n = batch[j]
        return F.cross_entropy(scores(j), torch.tensor(words[-n:], device=device), reduction="sum"), n

    def drift(j):
        """Écart entre l'IA qui apprend et son originale sur une question témoin, par mot."""
        return F.kl_div(F.log_softmax(scores(j), -1), F.log_softmax(origin[j].to(device).float(), -1), log_target=True, reduction="batchmean")

    with torch.no_grad():
        origin = {j: scores(j).to("cpu", torch.bfloat16) for j in range(stop, len(batch))}

    def check():
        with torch.no_grad():
            rows = [loss_of(j) for j in range(count, stop)]
        value = sum(float(a) for a, _ in rows) / sum(n for _, n in rows)
        if not math.isfinite(value):
            raise RuntimeError("Calcul de vérification impossible (nombre infini).")
        return value

    def gap():
        with torch.no_grad():
            return sum(float(drift(j)) for j in range(held, len(batch))) / max(1, len(batch) - held)

    before = check()
    say(f"Erreur avant l'entraînement : {before:.4f}")
    rate, best, kept, late, pace = float(spec.get("lr", 5e-4)), before, None, 0, max(5, math.ceil(count / accum))
    optimizer = torch.optim.AdamW(params, lr=rate, weight_decay=.01)
    order, guards = list(range(count)), list(range(stop, held))
    rnd.shuffle(order)
    rnd.shuffle(guards)
    # « steps » est un minimum : l'IA continue tant qu'elle répond mieux aux questions mises de côté, puis la meilleure version est reprise.
    part = float(spec.get("part") or 1)
    for step in range(longest_run):
        started = time.monotonic()
        for g in optimizer.param_groups:
            g["lr"] = rate * min(1, (step + 1) / 5)
        total = 0.0
        for j in range(accum):
            at = (step * accum + j) % count
            if at == 0 and step:
                rnd.shuffle(order)
            value, n = loss_of(order[at])
            if not torch.isfinite(value):
                raise RuntimeError("Erreur infinie : entraînement arrêté.")
            (value / n / accum).backward()
            total += float(value.detach()) / n / accum
        for j in range(GUARDS if guards else 0):            # ce qu'elle savait déjà ne doit pas bouger
            (KEEP * drift(guards[(step * GUARDS + j) % len(guards)]) / GUARDS).backward()
        torch.nn.utils.clip_grad_norm_(params, 1.0)
        optimizer.step()
        optimizer.zero_grad(set_to_none=True)
        done = step + 1
        if done == 1 or done % 5 == 0:
            say(f"Étape {done} · erreur {total:.4f}")
        if part < 1:                                        # part de la carte choisie dans « Configuration »
            time.sleep(min(60, (time.monotonic() - started) * (1 - part) / part))
        over = done == longest_run or done >= steps and time.time() - begin > hours * 3600
        if done % pace == 0 or over:
            now, moved = check(), gap()
            say(f"Étape {done} · erreur sur les questions mises de côté : {now:.4f} · écart avec l'IA d'origine : {moved:.4f}")
            now += moved                # apprendre sans oublier : les deux comptent pour choisir la meilleure version
            if now < best - max(.01, best * .005):
                best, kept, late = now, [p.detach().to("cpu", copy=True) for p in params], 0
            else:
                late, rate = late + 1, rate / 2         # plus de progrès : des pas plus petits, puis l'arrêt
            if over or late >= PATIENCE and done >= steps:
                break
    if kept:
        with torch.no_grad():
            for p, value in zip(params, kept):
                p.copy_(value)
    after, moved = check(), gap()
    say(f"Erreur après l'entraînement : {after:.4f} · écart avec l'IA d'origine : {moved:.4f}")
    keep_parent = {i: {k: (a, b * scale * RANK / ALPHA, ALPHA / RANK) for k, (a, b, scale) in row.items()} for i, row in parent.items() if i < index}
    folder = Path(spec["job"])
    save_adapter(torch, folder / "adapter", {**keep_parent, **lora})
    from .experience import BENCH
    blank = [False] * len(BENCH)            # l'examen de calcul se passe ensuite sur le PC principal, avec la vraie IA et Ollama
    report = {"baseline": {"loss": before, "validation_count": len(valid), "regression": blank}, "candidate": {"loss": after, "validation_count": len(valid), "regression": blank},
              "train_count": count, "steps": done, "base": spec["base"], "base_revision": spec["base_revision"], "parent": spec.get("parent"), "digest": spec["digest"], "method": "morceaux",
              "trainable_parameters": sum(p.numel() for p in params),
              "mesures": {"couches": file.layers, "apprises": len(tail), "appareil": "carte graphique" if device != "cpu" else "processeur", "bits": size * 8, "secondes": round(time.time() - begin),
                          "écart": round(moved, 4), "s_token_couche": sum(rates) / len(rates), "tokens": tokens}}
    secure_write(folder / "neural_report.json", json.dumps(report, ensure_ascii=False, indent=2).encode())
    file.close()


# ------------------------------------------------------------------ fabriquer le fichier de l'IA qui a appris
def graft(spec):
    """Copie le GGUF d'origine en y ajoutant ce que l'adaptateur a appris. Les tableaux changés sont gardés en 16 bits, sans nouvelle perte."""
    import torch
    source, out = Path(spec["gguf"]), Path(spec["out"])
    settings, tensors, end, align = gguf_file.layout(source)
    file, lora, changed = File(torch, source), load_adapter(torch, spec["adapter"], "cpu"), {}
    for i, row in lora.items():
        for short, (a, b, scale) in row.items():
            name = f"blk.{i}.attn_{short}.weight"
            changed[name] = (file.tensor(name) + b @ a * scale).to(torch.float16)
            if not torch.isfinite(changed[name]).all():
                raise RuntimeError("Le résultat contient un nombre infini : rien n'est gardé.")
    pad = lambda n: -(-n // align) * align
    head, place = [], 0
    for name, (dims, kind, _, octets) in tensors.items():
        size = changed[name].numel() * 2 if name in changed else math.prod(dims) // BLOCKS[kind][1] * BLOCKS[kind][0]
        text = name.encode()
        head.append(struct.pack("<Q", len(text)) + text + struct.pack("<I", len(dims)) + struct.pack(f"<{len(dims)}Q", *dims) + struct.pack("<IQ", F16 if name in changed else kind, place))
        place += pad(size)
    import hashlib
    digest = hashlib.sha256()
    with source.open("rb") as src, out.open("wb") as dst:
        def put(data):
            dst.write(data)
            digest.update(data)
        put(src.read(end))
        put(b"".join(head))
        put(b"\0" * (pad(dst.tell()) - dst.tell()))
        for name, (dims, kind, at, _) in tensors.items():
            if name in changed:
                put(changed[name].contiguous().numpy().tobytes())
            else:
                left = math.prod(dims) // BLOCKS[kind][1] * BLOCKS[kind][0]
                src.seek(at)
                while left:
                    data = src.read(min(left, 16 << 20))
                    if not data:
                        raise RuntimeError("Fichier d'origine incomplet.")
                    put(data)
                    left -= len(data)
            put(b"\0" * (pad(dst.tell()) - dst.tell()))
    file.close()
    print(json.dumps({"digest": digest.hexdigest(), "octets": out.stat().st_size, "tableaux": len(changed)}), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["train", "graft"])
    parser.add_argument("--spec", type=Path, required=True)
    args = parser.parse_args()
    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    if spec.get("calm"):
        try:                                    # l'ordinateur reste utilisable : tout autre programme passe avant
            import psutil
            psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS if os.name == "nt" else 10)
        except Exception:
            pass
    (train if args.command == "train" else graft)(spec)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("Atlas neuronal : " + str(exc)[:800], file=sys.stderr, flush=True)
        sys.exit(1)
