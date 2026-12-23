"""Limites d'allocation pour les nœuds : estimations, pas des quotas OS."""
import json
import math
import os
import re
from pathlib import Path
from .worker import secure_write

DEFAULT={"device":"auto","role":"layers","ram_gib":0,"vram_gib":0,"cpu_threads":0,"disk_gib":0,"offload":False,"model_root":""}
def validate(data):
    device=str(data.get("device","auto"))
    if device not in ("auto","cpu") and not re.fullmatch(r"cuda:[0-9]{1,2}",device):raise ValueError("Choisis auto, cpu ou cuda:N.")
    role=str(data.get("role","layers"))
    if role not in ("layers","experts"):raise ValueError("Rôle de nœud invalide.")
    result={"device":device,"role":role}
    for k in ("ram_gib","vram_gib","disk_gib"):
        v=float(data.get(k,0))
        if not math.isfinite(v) or not 0<=v<=100000:raise ValueError("Budget mémoire/disque invalide.")
        result[k]=v
    threads=int(data.get("cpu_threads",0))
    if not 0<=threads<=(os.cpu_count() or 1):raise ValueError("Nombre de threads CPU invalide.")
    offload=data.get("offload") is True
    if offload and role=="experts":raise ValueError("Experts distants résidents uniquement.")
    if offload and result["disk_gib"]<=0:raise ValueError("Le mode disque nécessite un budget disque positif.")
    root=str(data.get("model_root","")).strip()
    if root and not Path(root).is_absolute():raise ValueError("Chemin de modèles absolu.")
    return {**result,"cpu_threads":threads,"offload":offload,"model_root":root}
def read(root):
    p=Path(root)/"resource_limits.json"
    try:return validate(json.loads(p.read_text(encoding="utf-8")))
    except FileNotFoundError:return dict(DEFAULT)
def save(root,data):
    r=validate(data);secure_write(Path(root)/"resource_limits.json",json.dumps(r,ensure_ascii=False,indent=2).encode());return r
def cap(free,limit):return min(free,limit) if limit>0 else free
def probe(device,limits,base):
    import torch,shutil
    from .resources import memory_info
    ram=cap(memory_info()[1],limits["ram_gib"])
    disk=limits["disk_gib"] # poids déjà stockés sur ce volume ; plafond de poids assignés
    choice=device if device!="auto" else limits["device"]
    if choice=="auto":
        choice=max((f"cuda:{i}" for i in range(torch.cuda.device_count())),key=lambda x:torch.cuda.mem_get_info(int(x.split(":")[1]))[0],default="cpu")
    if choice=="cpu":
        info={"device":"cpu","free_gib":ram,"dtypes":["fp32","bf16","int4"]}
    else:
        idx=int(choice.split(":")[1]);torch.cuda.set_device(idx);free,total=torch.cuda.mem_get_info(idx)
        info={"device":choice,"free_gib":cap(free/1024**3,limits["vram_gib"]),"total_gib":total/1024**3,
              "dtypes":["fp32","bf16","int4"] if torch.cuda.is_bf16_supported() else ["fp32","int4"]}
    return {**info,"role":limits["role"],"ram_gib":ram,"disk_gib":disk,"offload":limits["offload"],"cpu_threads":limits["cpu_threads"],"model_volume_free_gib":round(shutil.disk_usage(base).free/1024**3,2)}
