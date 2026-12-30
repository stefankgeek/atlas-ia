"""Profil matériel conservateur et mesures Ollama."""
import re
import ctypes
import os
import platform
import shutil
import subprocess
import time

# Taille approximative des fichiers quantifiés par défaut, pas celle nécessaire en exécution.
CATALOG = {
    "qwen3:0.6b": {"label":"Éco • dense 0.6B","size":"0,523 Go","gb":0.523,"rank":0,"moe":False},
    "qwen3:1.7b": {"label":"Très léger • dense 1.7B","size":"1,4 Go","gb":1.4,"rank":1,"moe":False},
    "qwen2.5:3b": {"label":"Léger • dense 3B","size":"1,9 Go","gb":1.9,"rank":2,"moe":False},
    "qwen3:4b": {"label":"Léger • dense 4B","size":"2,5 Go","gb":2.5,"rank":3,"moe":False},
    "qwen2.5:7b": {"label":"Polyvalent • dense 7B","size":"4,7 Go","gb":4.7,"rank":4,"moe":False},
    "qwen3:8b": {"label":"Polyvalent • dense 8B","size":"5,2 Go","gb":5.2,"rank":5,"moe":False},
    "qwen2.5:14b": {"label":"Avancé • dense 14B","size":"9 Go","gb":9,"rank":6,"moe":False},
    "qwen3:14b": {"label":"Avancé • dense 14B","size":"9,3 Go","gb":9.3,"rank":7,"moe":False},
    "qwen3:30b": {"label":"MoE • 30B total, ~3B actifs","size":"19 Go","gb":19,"rank":9,"moe":True},
    "qwen3:235b": {"label":"Ferme • MoE 235B","size":"142 Go","gb":142,"rank":18,"moe":True},
    "qwen3-coder:30b": {"label":"Code • MoE 30B","size":"19 Go","gb":19,"rank":8,"moe":True},
    "qwen2.5-coder:7b": {"label":"Code • dense 7B","size":"4,7 Go","gb":4.7,"rank":4,"moe":False},
    "gpt-oss:20b": {"label":"Raisonnement • MoE 20B","size":"14 Go","gb":14,"rank":8,"moe":True},
    "gpt-oss:120b": {"label":"Raisonnement • MoE 120B","size":"65 Go","gb":65,"rank":14,"moe":True},
    "qwen2.5:32b": {"label":"Avancé • dense 32B","size":"20 Go","gb":20,"rank":8,"moe":False},
    # v0.9.4 : modèles qui voient (images, captures d'écran, documents photographiés). Rang bas : jamais
    # choisis d'office pour le texte ; Atlas les prend tout seul quand une image est jointe.
    "qwen3-vl:2b-instruct": {"label":"Vision • dense 2B (images)","size":"1,9 Go","gb":1.9,"rank":1,"moe":False,"vision":True},
    "qwen3-vl:4b-instruct": {"label":"Vision • dense 4B (images)","size":"3,3 Go","gb":3.3,"rank":1,"moe":False,"vision":True},
    "qwen3-vl:8b-instruct": {"label":"Vision • dense 8B (images)","size":"6,2 Go","gb":6.2,"rank":2,"moe":False,"vision":True},
    "qwen2.5vl:3b": {"label":"Vision • dense 3B (images)","size":"3,2 Go","gb":3.2,"rank":1,"moe":False,"vision":True},
    "gemma3:4b": {"label":"Vision • dense 4B (images)","size":"3,3 Go","gb":3.3,"rank":1,"moe":False,"vision":True},
    "qwen2.5vl:7b": {"label":"Vision • dense 7B (images)","size":"6 Go","gb":6,"rank":2,"moe":False,"vision":True},
}

EXTRA = {}      # v0.28.0 : IA du catalogue ouvert, remplies par ``hub``


def memory_info():
    total=available=0.0
    if os.name=="nt":
        try:
            class Memory(ctypes.Structure):
                _fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong)]+[
                    (n,ctypes.c_ulonglong) for n in ("total","available","page","availpage","virtual","availvirtual","extended")]
            m=Memory();m.length=ctypes.sizeof(m)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                total,available=m.total/1024**3,m.available/1024**3
        except Exception:
            pass
    else:
        try:
            total=os.sysconf("SC_PHYS_PAGES")*os.sysconf("SC_PAGE_SIZE")/1024**3
            available=os.sysconf("SC_AVPHYS_PAGES")*os.sysconf("SC_PAGE_SIZE")/1024**3
        except (ValueError,OSError,AttributeError):
            pass
        try:
            with open("/proc/meminfo",encoding="ascii") as f:
                for line in f:
                    if line.startswith("MemAvailable:"):
                        available=int(line.split()[1])/1024**2
        except (OSError,ValueError):
            pass
    return round(total,1),round(available,1)


def context_for(vram, size_gb, kv8=False):
    """v0.63.0 : le plus long contexte qui tient sur une carte, à côté des poids. Une discussion mieux relue, c'est une IA qui dérive moins.

    La mémoire de conversation (cache KV) coûte environ 0,17 Go par millier de tokens jusqu'à 14 milliards de paramètres, davantage au-delà.
    2,5 Go restent libres pour Windows et les calculs. ``kv8`` : « Économiser la mémoire du contexte » le garde en 8 bits au lieu de 16.

    v0.63.1 : une IA dont les poids tiennent sur la carte a au moins 8192 tokens. Avec 4096, les consignes et la discussion ne laissaient
    presque rien à la réponse, et le choix changeait avec la mémoire vive libre du moment, ce qui rechargeait l'IA."""
    per=(0.17 if size_gb<12 else 0.30)*(0.55 if kv8 else 1)
    return max((c for c in (16384,32768) if vram and size_gb+per*c/1000+2.5<=vram),default=8192 if vram and size_gb+2.5<=vram else 0)


def model_profile(hw, size_gb):
    """Estimate, never guarantee fit; keeps headroom for KV cache and OS."""
    free=float(hw.get("ram_free",hw.get("ram",0)) or 0)
    # gpu = cartes CUDA (nvidia-smi) ; gpu_other = AMD/Intel utilisées par Ollama via Vulkan ou ROCm (mémoire totale connue seulement).
    vram=max((float(g.get("free",g.get("vram",0)) or 0) for g in [*hw.get("gpu",[]),*hw.get("gpu_other",[])]),default=0)
    # Excluding pooled VRAM across devices makes this a deliberately conservative estimate.
    budget=max(max(0,free-2)*0.72,max(0,vram-1)*0.85)
    headroom=max(0,max(free-3,vram-1)-float(size_gb))
    ctx=4096 if headroom<4 else 8192 if headroom<12 else 16384 if headroom<28 else 32768
    # Mémoire totale de la carte, et non mémoire libre : le contexte ne doit pas changer dès que l'IA est chargée.
    ctx=max(ctx,context_for(max((float(g.get("vram",0) or 0) for g in [*hw.get("gpu",[]),*hw.get("gpu_other",[])]),default=0),float(size_gb),bool(hw.get("kv8"))))
    return {"budget_gb":round(budget,1),"ctx":ctx,"predict":1024 if ctx==4096 else 2048 if ctx==8192 else 4096,
            "fit":bool(size_gb>0 and size_gb<=budget)}


def recommend(hw):
    choices=[(v["rank"],-v["gb"],k) for k,v in CATALOG.items() if "coder" not in k and not v.get("vision") and model_profile(hw,v["gb"])["fit"]]
    return max(choices)[2] if choices else "qwen2.5:3b"


def only_meaning(name):
    """v0.69.0 : une IA qui compare le sens des textes ne sait pas répondre : jamais dans le chat."""
    return bool(re.search(r"embed|paraphrase-multilingual|minilm|\bbge-|\be5-",str(name).lower()))


def select_installed(items,hw,limit=0):
    """``limit`` (Go) : le mode Économique préfère une IA plus petite, s'il y en a une."""
    # v0.22.0 : un modèle « Non censuré » ne répond que dans le chat, quand l'option est active.
    from .uncensored import is_uncensored
    items=[x for x in items if not is_uncensored(x.get("name")) and not x.get("reparti") and not only_meaning(x.get("name"))]   # v0.48.0 : l'IA répartie se choisit à la main
    if not items:
        raise ValueError("Aucun modèle local installé.")
    # v0.25.0 : un modèle de vision ne répond au texte que s'il est seul.
    items=[x for x in items if not CATALOG.get(x.get("name"),{}).get("vision")] or items
    rows=[]
    for item in items:
        name=item.get("name","")
        info=CATALOG.get(name) or EXTRA.get(name,{})
        size=float(item.get("size",0) or 0)/1e9 or info.get("gb",0)
        prof=model_profile(hw,size)
        rank=info.get("rank",min(8,max(1,size/2))) 
        rows.append((name,prof,size,rank))
    fits=[r for r in rows if r[1]["fit"]]
    fits=[r for r in fits if limit and r[2]<=limit] or fits
    # If none fits, report the smallest candidate; user may see explicit warning.
    winner=max(fits,key=lambda r:(r[3],-r[2])) if fits else min(rows,key=lambda r:r[2] if r[2]>0 else 1e9)
    return winner[0],winner[1]


_OTHER=[]


def _linux_amd():
    """Linux : cartes AMD dédiées (≥ 2 Go) lues dans /sys/class/drm, nom complet via lspci si disponible."""
    rows=[]
    import glob
    for card in sorted(glob.glob("/sys/class/drm/card[0-9]*/device")):
        try:
            if open(card+"/vendor").read().strip()!="0x1002":continue
            gb=round(int(open(card+"/mem_info_vram_total").read().strip())/1024**3,1)
        except (OSError,ValueError):continue
        if gb<2:continue
        name="AMD Radeon"
        try:
            slot=os.path.basename(os.path.realpath(card))
            out=subprocess.run(["lspci","-s",slot],capture_output=True,text=True,errors="replace",timeout=4).stdout.strip()
            if out:name=out.split(": ",1)[-1]
        except (OSError,subprocess.TimeoutExpired):pass
        rows.append({"name":name,"vram":gb,"vendor":"amd"})
    return rows


def other_gpus():
    """Cartes AMD/Intel dédiées (≥ 2 Go), lues une seule fois par processus : registre (Windows) ou sysfs (Linux).

    Ollama les utilise via Vulkan ou ROCm ; v0.9.9 : chaque carte AMD porte aussi sa compatibilité
    PyTorch ROCm (champ « support »), utilisée pour l'entraînement."""
    if _OTHER:return list(_OTHER[0])
    if os.name!="nt":
        from .gpu import amd_support
        rows=[{**r,"support":amd_support(r["name"])} for r in _linux_amd()]
        _OTHER[:]=[rows]
        return list(rows)
    rows=[]
    try:
        import winreg
        root=r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,root) as cls:
            for i in range(winreg.QueryInfoKey(cls)[0]):
                sub=winreg.EnumKey(cls,i)
                if not sub.isdigit():continue
                try:
                    with winreg.OpenKey(cls,sub) as k:
                        name=str(winreg.QueryValueEx(k,"DriverDesc")[0])
                        try:size=int(winreg.QueryValueEx(k,"HardwareInformation.qwMemorySize")[0])
                        except OSError:
                            raw=winreg.QueryValueEx(k,"HardwareInformation.MemorySize")[0]
                            size=int.from_bytes(raw[:4],"little") if isinstance(raw,bytes) else int(raw)
                except (OSError,ValueError,TypeError):continue
                low=name.lower();gb=round(size/1024**3,1)
                if "nvidia" in low or gb<2:continue
                rows.append({"name":name,"vram":gb,"vendor":"amd" if ("amd" in low or "radeon" in low) else "intel" if "intel" in low else "autre"})
    except (OSError,ImportError):pass
    from .gpu import amd_support
    rows=[{**r,"support":amd_support(r["name"])} if r["vendor"]=="amd" else r for r in rows]
    _OTHER[:]=[rows]
    return rows


def hardware():
    ram,free=memory_info()
    gpu=[]
    try:
        proc=subprocess.run(["nvidia-smi","--query-gpu=index,name,memory.total,memory.free","--format=csv,noheader,nounits"],
            capture_output=True,text=True,errors="replace",timeout=4,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        for line in proc.stdout.splitlines():
            index,name,total,av=line.split(",",3)
            gpu.append({"index":int(index.strip()),"name":name.strip(),"vram":round(float(total.strip())/1024,1),
                        "free":round(float(av.strip())/1024,1)})
    except (OSError,ValueError,subprocess.TimeoutExpired):pass
    hw={"ram":ram,"ram_free":free,"gpu":gpu,"gpu_other":other_gpus(),"cores":os.cpu_count() or 1,"cpu":platform.processor() or platform.machine(),
        "system":platform.system()}
    hw["recommended"]=recommend(hw)
    return hw


def generation_metrics(result,model):
    count=int(result.get("eval_count",0) or 0); dur=int(result.get("eval_duration",0) or 0)
    inp=int(result.get("prompt_eval_count",0) or 0); indur=int(result.get("prompt_eval_duration",0) or 0)
    return {"model":model,"tokens":count,"tokens_per_sec":round(count*1e9/dur,2) if dur else None,
            "prompt_tokens":inp,"prompt_tokens_per_sec":round(inp*1e9/indur,2) if indur else None,
            "total_sec":round(float(result.get("total_duration",0) or 0)/1e9,3),
            "load_sec":round(float(result.get("load_duration",0) or 0)/1e9,3),
            "done_reason":str(result.get("done_reason",""))[:40],"timestamp":time.time()}
