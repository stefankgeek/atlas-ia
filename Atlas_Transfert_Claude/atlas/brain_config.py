"""Catalogue des véritables modèles locaux et profils d'apprentissage prudents."""
import ctypes
import os
import shutil
from pathlib import Path
from .resources import model_profile

IDENTITY="""Tu es Atlas, une intelligence artificielle personnelle qui fonctionne sur l'ordinateur de son utilisateur.
Tu réponds en français par défaut, tu raisonnes rigoureusement, tu écris du code testable et tu signales les incertitudes.
Tu ne prétends jamais avoir effectué une action, un test, une recherche ou un entraînement qui n'a pas été effectué.
Le modèle s'appuie sur des poids préentraînés Qwen3 personnalisables. La mémoire, la recherche et les outils d'Atlas sont distincts des poids neuronaux.
"""

# Les poids quantifiés Ollama et les checkpoints Transformers complets sont des formats distincts.
# L'alias est MoE uniquement pour la variante dont les poids ont réellement cette architecture.
BRAINS={
 "mini":{"alias":"atlas-dense:1.7b","ollama":"qwen3:1.7b","repo":"Qwen/Qwen3-1.7B","gb":1.4,"rank":1,"moe":False,"arch":"qwen3","train_vram":8,"train_vram16":8,"train_ram":10,"disk":9},
 "light":{"alias":"atlas-dense:4b","ollama":"qwen3:4b","repo":"Qwen/Qwen3-4B","gb":2.5,"rank":3,"moe":False,"arch":"qwen3","train_vram":12,"train_vram16":14,"train_ram":16,"disk":15},
 "medium":{"alias":"atlas-dense:8b","ollama":"qwen3:8b","repo":"Qwen/Qwen3-8B","gb":5.2,"rank":5,"moe":False,"arch":"qwen3","train_vram":20,"train_vram16":24,"train_ram":24,"disk":27},
 "large":{"alias":"atlas-dense:14b","ollama":"qwen3:14b","repo":"Qwen/Qwen3-14B","gb":9.3,"rank":7,"moe":False,"arch":"qwen3","train_vram":32,"train_vram16":36,"train_ram":40,"disk":42},
 "moe":{"alias":"atlas-moe:30b","ollama":"qwen3:30b","repo":"Qwen/Qwen3-30B-A3B","gb":19,"rank":10,"moe":True,"arch":"qwen3_moe","train_vram":44,"train_vram16":72,"train_ram":64,"disk":95,"params_b":30.5,"active_b":3.3},
 "max":{"alias":"atlas-moe:235b","ollama":"qwen3:235b","repo":"Qwen/Qwen3-235B-A22B","gb":142,"rank":18,"moe":True,"arch":"qwen3_moe","train_vram":192,"train_vram16":520,"train_ram":256,"disk":650,"params_b":235,"active_b":22},
}

def recommended_brain(hw):
    fit=[(v["rank"],key) for key,v in BRAINS.items() if model_profile(hw,v["gb"])["fit"]]
    return max(fit)[1] if fit else "mini"

def power_on_ac():
    if os.name!="nt":return None
    try:
        class Status(ctypes.Structure):
            _fields_=[("ac",ctypes.c_ubyte),("flags",ctypes.c_ubyte),("pct",ctypes.c_ubyte),("system",ctypes.c_ubyte),
                      ("life",ctypes.c_ulong),("full",ctypes.c_ulong)]
        s=Status()
        if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)):
            return True if s.ac==1 else False if s.ac==0 else None
    except Exception:pass
    return None

def training_profile(hw,key,disk_free=None,*,total=False,need_download=False):
    if key not in BRAINS:raise ValueError("Variante inconnue.")
    b=BRAINS[key]
    from .gpu import trainable_amd
    devices=hw.get("gpu",[]);backend="cuda"
    if not devices:
        # v0.9.9 : carte AMD compatible PyTorch ROCm (RX 7000/9000 sous Windows, RX 6800+ sous Linux).
        # Entraînement LoRA en 16 bits (bitsandbytes 4 bits non garanti sur ROCm) : VRAM plus élevée.
        devices=trainable_amd(hw);backend="rocm" if devices else ""
    need=b["train_vram16"] if backend=="rocm" else b["train_vram"]
    chosen=max(enumerate(devices),key=lambda x:float(x[1].get("vram" if total else "free",0) or 0),default=(0,{}))
    gpu=chosen[1];amount=float(gpu.get("vram" if total else "free",0) or 0)
    # La marge est indicative, la vérification CUDA/ROCm et l'échec OOM restent possibles.
    reasons=[]
    if not devices:
        amd=[g for g in hw.get("gpu_other",[]) if g.get("vendor")=="amd" and g.get("support")]
        reasons.append((amd[0]["support"]["training"]+" ") if amd else
                       "Aucune carte compatible détectée : l'entraînement LoRA du modèle Atlas exige NVIDIA (CUDA) ou une carte AMD "
                       "compatible PyTorch ROCm (RX 7000/9000 sous Windows, RX 6800 et plus sous Linux). ")
        reasons[-1]+="Le modèle reste utilisable pour discuter, et la croissance neuronale DNGE/ANRE fonctionne sur CPU."
    elif amount<need:reasons.append(f"VRAM {'NVIDIA' if backend=='cuda' else 'AMD'} {'totale' if total else 'libre'} {amount:.1f} Go ; "
                                    f"profil prudent ≥ {need} Go{' (LoRA 16 bits sur AMD)' if backend=='rocm' else ''}.")
    ram=float(hw.get("ram",0) or 0)
    if ram<b["train_ram"]:reasons.append(f"RAM {ram:.1f} Go ; profil prudent ≥ {b['train_ram']} Go.")
    if not total and float(hw.get("ram_free",0) or 0)<min(8,b["train_ram"]/4):reasons.append("Pas assez de RAM actuellement disponible.")
    needed=b["disk"] if need_download else 3
    if disk_free is not None and disk_free<needed:reasons.append(f"Espace disque libre insuffisant (environ {needed} Go requis).")
    return {"eligible":not reasons,"reasons":reasons,"gpu_index":int(gpu.get("index",chosen[0])),"backend":backend,
            "gpu_name":gpu.get("name",""),"estimated_vram":need,"ram_required":b["train_ram"],"disk_required":needed}

# v0.10.0 : entraînement LoRA sur processeur (lent), réservé aux petits modèles denses.
# RAM : poids float32 (≈ 4 octets/paramètre) + activations ; estimation volontairement prudente.
CPU_TRAIN={"mini":{"ram":16,"params_b":1.7},"light":{"ram":32,"params_b":4.0}}
CPU_MAX_LENGTH=512

def cpu_training_profile(hw,key,disk_free=None,steps=40):
    """Profil processeur : RAM totale, RAM libre, disque. Durée = estimation grossière, pas une mesure."""
    if key not in BRAINS:raise ValueError("Variante inconnue.")
    reasons=[]
    if key not in CPU_TRAIN:
        reasons.append("Sur processeur, seuls les modèles mini (1,7B) et léger (4B) sont entraînables.")
        return {"eligible":False,"reasons":reasons,"backend":"cpu","estimated_minutes":None,"ram_required":None}
    need=CPU_TRAIN[key]["ram"];ram=float(hw.get("ram",0) or 0);free=float(hw.get("ram_free",0) or 0)
    # Un PC « 16 Go » annonce souvent 15,7 Go : tolérance de 10 %.
    if ram<need*0.9:reasons.append(f"RAM {ram:.1f} Go ; il faut au moins {need} Go pour entraîner ce modèle sur processeur.")
    elif free and free<need*0.6:reasons.append(f"RAM libre {free:.1f} Go ; ferme des applications (environ {need*0.6:.0f} Go libres conseillés).")
    if disk_free is not None and disk_free<3:reasons.append("Espace disque libre insuffisant (environ 3 Go requis).")
    cores=max(1,int(hw.get("cores",1) or 1))
    # ≈ 15 s par exemple et par milliard de paramètres sur 8 cœurs, 4 exemples par étape, + évaluation.
    per_example=15*CPU_TRAIN[key]["params_b"]*8/min(cores,32)
    minutes=round((steps*4*per_example+120*CPU_TRAIN[key]["params_b"])/60)
    return {"eligible":not reasons,"reasons":reasons,"backend":"cpu","estimated_minutes":minutes,"ram_required":need,
            "gpu_index":-1,"gpu_name":"Processeur ("+str(cores)+" cœurs)"}

def recommend_training(hw):
    possible=[(v["rank"],k) for k,v in BRAINS.items() if training_profile(hw,k,total=True)["eligible"]]
    return max(possible)[1] if possible else None

def free_disk(path):
    try:return round(shutil.disk_usage(path).free/1024**3,1)
    except OSError:return 0

def base_folder(root,key):
    if key not in (*BRAINS,"native"):raise ValueError("Variante inconnue.")
    return Path(root)/"bases"/key

def base_revision(root,key):
    import json
    try:return str(json.loads((base_folder(root,key)/"atlas_prepared.json").read_text(encoding="utf-8")).get("revision",""))
    except (OSError,ValueError,TypeError):return ""

def prepared_base(root,key):
    import json
    p=base_folder(root,key)
    try:
        meta=json.loads((p/"atlas_prepared.json").read_text(encoding="utf-8"))
        cfg=json.loads((p/"config.json").read_text(encoding="utf-8"))
        if meta.get("repo")!=BRAINS[key]["repo"] or cfg.get("model_type")!=BRAINS[key]["arch"] or not meta.get("revision"):return False
        index=p/"model.safetensors.index.json"
        if index.is_file():
            shards=set(json.loads(index.read_text(encoding="utf-8"))["weight_map"].values())
            if not shards or any(Path(n).name!=n or not n.endswith(".safetensors") or not (p/n).is_file() or (p/n).stat().st_size==0 for n in shards):return False
        elif not (p/"model.safetensors").is_file():return False
        return bool((p/"tokenizer_config.json").is_file())
    except (OSError,ValueError,TypeError,KeyError):return False
