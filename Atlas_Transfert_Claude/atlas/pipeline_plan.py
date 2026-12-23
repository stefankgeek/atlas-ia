"""Planification sur les tailles réelles Safetensors, sans charger les poids."""
import hashlib
import json
import struct
from functools import lru_cache
from pathlib import Path

GIB=1024**3
DTYPE_BYTES={"F64":8,"F32":4,"BF16":2,"F16":2,"I64":8,"I32":4,"I16":2,"I8":1,"U8":1,"BOOL":1}
MAX_SEQ=1024
def checkpoint(base):
    base=Path(base)
    cfg=json.loads((base/"config.json").read_text(encoding="utf-8"))
    meta=json.loads((base/"atlas_prepared.json").read_text(encoding="utf-8"))
    if cfg.get("model_type") not in ("qwen3","qwen3_moe") or not meta.get("revision"):
        raise ValueError("Checkpoint Atlas Qwen3 préparé obligatoire.")
    if base.name=="native" and meta.get("origin")!="atlas-native":raise ValueError("Origine du checkpoint natif non confirmée.")
    n=int(cfg["num_hidden_layers"])
    if not 1<=n<=256:raise ValueError("Nombre de couches invalide.")
    if cfg.get("use_sliding_window") or cfg.get("rope_scaling"):
        raise ValueError("Fenêtre glissante / RoPE redimensionné non pris en charge.")
    index=base/"model.safetensors.index.json"
    files={}
    if index.exists():
        mapping=json.loads(index.read_text(encoding="utf-8"))["weight_map"]
        for k,f in mapping.items():files.setdefault(f,set()).add(k)
    else:files={"model.safetensors":None}
    tensors={}
    signature=hashlib.sha256((base/"config.json").read_bytes()+str(meta["revision"]).encode())
    for name,needed in sorted(files.items()):
        if Path(name).name!=name or not name.endswith(".safetensors"):raise ValueError("Nom de shard invalide.")
        with (base/name).open("rb") as f:
            size=struct.unpack("<Q",f.read(8))[0]
            if not 0<size<=100_000_000:raise ValueError("En-tête Safetensors invalide.")
            raw=f.read(size)
        header=json.loads(raw)
        signature.update(name.encode()+raw)
        # Contrôle des octets de poids, pas seulement des noms ou de la révision.
        with (base/name).open("rb") as f:
            while chunk:=f.read(8*1024**2):signature.update(chunk)
        for k,v in header.items():
            if k=="__metadata__" or needed is not None and k not in needed:continue
            if k in tensors or v["dtype"] not in DTYPE_BYTES:raise ValueError("Tenseur incompatible.")
            a,b=v["data_offsets"];shape=v["shape"]
            import math
            if not 0<=a<=b<=(base/name).stat().st_size-8-size or math.prod(shape)*DTYPE_BYTES[v["dtype"]]!=b-a:
                raise ValueError("Tenseur incomplet.")
            tensors[k]={"file":name,"elements":math.prod(shape),"shape":shape}
        if needed is not None and not needed<=tensors.keys():raise ValueError("Index incomplet.")
    emb="model.embed_tokens.weight";head="lm_head.weight"
    if emb not in tensors or "model.norm.weight" not in tensors:raise ValueError("Embedding ou normalisation absent.")
    if head not in tensors and not cfg.get("tie_word_embeddings"):raise ValueError("Tête de sortie manquante.")
    if head not in tensors:head=emb
    layer=[sum(v["elements"] for k,v in tensors.items() if k.startswith(f"model.layers.{i}.")) for i in range(n)]
    quant_names={"q_proj","k_proj","v_proj","o_proj","gate_proj","up_proj","down_proj"}
    qlayers=[]
    for i in range(n):
        size=0
        for k,v in tensors.items():
            if not k.startswith(f"model.layers.{i}."):continue
            shape=v["shape"]
            if len(shape)==2 and k.endswith(".weight") and k.split(".")[-2] in quant_names:
                size+=shape[0]*((shape[1]+63)//64)*36 # 32 octets de nibbles + 4 d'échelle
            else:size+=v["elements"]*4
        qlayers.append(size)
    experts=[{} for _ in range(n)]
    import re
    for key,v in tensors.items():
        hit=re.match(r"model\.layers\.(\d+)\.mlp\.experts\.(\d+)\.",key)
        if hit:
            i,j=map(int,hit.groups())
            experts[i][str(j)]=experts[i].get(str(j),0)+v["elements"]
    if not all(layer):raise ValueError("Couches manquantes.")
    return {"fingerprint":signature.hexdigest(),"revision":meta["revision"],"arch":cfg["model_type"],
            "layers":layer,"int4_layers":qlayers,"experts":experts,"embedding":tensors[emb]["elements"],"head":tensors[head]["elements"]+tensors["model.norm.weight"]["elements"],
            "hidden":cfg["hidden_size"],"vocab":cfg["vocab_size"],"head_key":head,"tensors":tensors}

def public_manifest(manifest):
    return {k:v for k,v in manifest.items() if k!="tensors"}

def stage_bytes(m,a,b,dtype):
    scale=2 if dtype=="bf16" else 4
    middle=sum(m["int4_layers"][a:b]) if dtype=="int4" else scale*sum(m["layers"][a:b])
    return middle+scale*((m["embedding"] if a==0 else 0)+(m["head"] if b==len(m["layers"]) else 0))

def memory_budget(node,training):
    return max(0,(float(node["free_gib"])-(3 if training else 1.5))*(.60 if training else .82)*GIB)

def stage_fits(m,node,a,b,dtype,training):
    if dtype not in node["dtypes"] or training and (dtype=="int4" or node.get("offload")):return False
    need=stage_bytes(m,a,b,dtype);budget=memory_budget(node,training)
    # Checkpoint Safetensors source is loaded one layer in CPU memory before transfer.
    if "ram_gib" in node and max([*m["layers"][a:b],m["embedding"] if a==0 else 0,m["head"] if b==len(m["layers"]) else 0])*4>max(0,(node["ram_gib"]-1)*.8)*GIB:return False
    if node.get("offload"):
        if need>float(node.get("disk_gib",0))*GIB:return False
        peak=max([stage_bytes(m,i,i+1,dtype) for i in range(a,b)])
        return peak<=budget
    return need<=budget

def plan(m,nodes,dtype="bf16",training=False):
    if dtype not in ("bf16","fp32","int4"):raise ValueError("Précision inconnue.")
    if dtype=="int4" and ("int4_layers" not in m or training):raise ValueError("INT4 réservé à l'inférence dans cette version.")
    n=len(m["layers"])
    if not 2<=len(nodes)<=min(n,32):raise ValueError("Deux à trente-deux nœuds, au moins une couche par nœud.")
    budgets=[float(node.get("disk_gib",0))*GIB if node.get("offload") else memory_budget(node,training) for node in nodes]
    @lru_cache(None)
    def solve(i,a):
        if i==len(nodes):return (0,()) if a==n else None
        best=None
        for b in range(a+1,n-(len(nodes)-i-1)+1):
            need=stage_bytes(m,a,b,dtype)
            if need>budgets[i]:break
            if not stage_fits(m,nodes[i],a,b,dtype,training):continue
            tail=solve(i+1,b)
            if tail is None:continue
            cost=max(need/max(budgets[i],1),tail[0])
            if best is None or cost<best[0]:best=(cost,((a,b,need),)+tail[1])
        return best
    result=solve(0,0)
    if result is None:raise ValueError("Budget mémoire/disque insuffisant pour ces couches, leur marge et cet ordre.")
    return [{"index":i,"name":nodes[i]["name"],"start":a,"end":b,"weight_gib":round(size/GIB,3),
             "budget_gib":round(budgets[i]/GIB,3),"device":nodes[i]["device"],"offload":bool(nodes[i].get("offload"))} for i,(a,b,size) in enumerate(result[1])]

def adaptive_plan(m,infos,dtype,training):
    """Privilégie les nœuds mémoire, puis disque. Essaie sous-ensembles et ordres raisonnables."""
    eligible=[(i,x) for i,x in enumerate(infos) if x and dtype in x["dtypes"] and not (training and (x.get("offload") or dtype=="int4"))]
    if len(eligible)<2:raise ValueError("Moins de deux nœuds compatibles disponibles.")
    eligible.sort(key=lambda pair:(bool(pair[1].get("offload")), -memory_budget(pair[1],training)))
    # Essaie les nœuds rapides/mémoire d'abord, puis plus de capacité et des ordres inversés.
    resident=sum(not x.get("offload") for _,x in eligible)
    ceiling=min(len(eligible),len(m["layers"]),32)
    resident=min(resident,ceiling)
    counts=list(range(resident,1,-1))+list(range(max(2,resident+1),ceiling+1))
    for count in counts:
        chosen=eligible[:count]
        for order in (chosen,list(reversed(chosen)),chosen[1:]+chosen[:1]):
            try:return [i for i,_ in order],plan(m,[x for _,x in order],dtype,training)
            except ValueError:pass
    raise ValueError("Aucun découpage admissible avec les nœuds disponibles.")

def remove_experts(m,pairs):
    result={**m,"layers":list(m["layers"])}
    seen=set()
    for i,j in pairs:
        if (i,j) in seen or not 0<=i<len(m["layers"]) or str(j) not in m.get("experts",[])[i]:raise ValueError("Expert non valide.")
        seen.add((i,j));result["layers"][i]-=m["experts"][i][str(j)]
    return result

def distribute_experts(m,infos,dtype):
    """Placement résident des experts entiers auprès de nœuds dédiés (inférence)."""
    if dtype not in ("bf16","fp32") or m["arch"]!="qwen3_moe":return {}
    scale=2 if dtype=="bf16" else 4
    budgets={i:memory_budget(h,False) for i,h in enumerate(infos) if h and h.get("role")=="experts" and dtype in h["dtypes"]}
    assigned={i:[] for i in budgets}
    for l,row in enumerate(m.get("experts",[])):
        for j,c in sorted(row.items(),key=lambda x:int(x[0])):
            eligible=[i for i,b in budgets.items() if b>=c*scale and ("ram_gib" not in infos[i] or c*4<max(0,(infos[i]["ram_gib"]-1)*.8)*GIB)]
            if not eligible:continue
            i=max(eligible,key=lambda i:budgets[i]);assigned[i].append([l,int(j)]);budgets[i]-=c*scale
    return {i:pairs for i,pairs in assigned.items() if pairs}
