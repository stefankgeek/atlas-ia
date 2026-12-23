"""Superviseur de rig multi-GPU Atlas. Un processus TLS distinct par GPU/CPU.
Identités persistantes, empreinte du checkpoint calculée une fois sur le rig.
Aucun service public, pas de découverte ou exécution de code à distance.
"""
import argparse
import csv
import json
import math
import multiprocessing as mp
import os
import socket
import subprocess
import time
from pathlib import Path
from .worker import setup,server_context,secure_write
from .pipeline import StageService,StageServer,private_ip,read_nodes,rpc,offline,DATA
from .pipeline_plan import checkpoint
from .brain_config import BRAINS,base_folder
from .resources import memory_info
from .limits import validate as validate_limits,probe as probe_limits,read as read_limits
from .cluster import validate_node

MAX_WORKERS=16
MAX_CLUSTER=32
DEFAULT={"name":"","bind":"127.0.0.1","base":"mini","port":9600,
         "gpus":"auto","cpu":False,"ram_gib":0,"vram_gib":0,"cpu_threads":0,"model_root":"","role":"layers"}
def validate_config(data):
    name=str(data.get("name","")).strip() or socket.gethostname()
    if not name or len(name)>70:raise ValueError("Nom du rig : 70 caractères maximum.")
    bind=str(data.get("bind","127.0.0.1"));base=str(data.get("base","mini"));port=int(data.get("port",9600))
    if not private_ip(bind):raise ValueError("IPv4 privée/VPN ou 127.0.0.1 uniquement.")
    if base not in (*BRAINS,"native"):raise ValueError("Modèle inconnu.")
    if not 1024<=port<=65535-64:raise ValueError("Port de départ invalide.")
    gpus=data.get("gpus","auto")
    if gpus!="auto":
        if not isinstance(gpus,list) or any(type(x)!=int or not 0<=x<64 for x in gpus) or len(set(gpus))!=len(gpus):raise ValueError("Liste d'indices GPU unique requise.")
        if len(gpus)>MAX_WORKERS:raise ValueError("16 GPU maximum par rig.")
    l=validate_limits({**data,"device":"auto","offload":False})
    cpu=data.get("cpu") is True
    if gpus==[] and not cpu:raise ValueError("Choisis un GPU ou un nœud CPU.")
    return {"name":name,"bind":bind,"base":base,"port":port,"gpus":gpus,"cpu":cpu,**{k:l[k] for k in ("ram_gib","vram_gib","cpu_threads","role","model_root")}}
def get_config(root):
    p=Path(root)/"rig.json"
    try:return validate_config(json.loads(p.read_text(encoding="utf-8")))
    except FileNotFoundError:return validate_config(DEFAULT)
def save_config(root,data):
    r=validate_config(data);secure_write(Path(root)/"rig.json",json.dumps(r,ensure_ascii=False,indent=2).encode());return r

def inventory():
    os.environ.setdefault("CUDA_DEVICE_ORDER","PCI_BUS_ID")
    import torch
    rows=[]
    for i in range(torch.cuda.device_count()):
        free,total=torch.cuda.mem_get_info(i)
        rows.append({"index":i,"name":torch.cuda.get_device_name(i),"free_gib":round(free/1024**3,3),"total_gib":round(total/1024**3,3)})
    ram,free=memory_info()
    return {"gpus":rows,"ram_gib":ram,"ram_free_gib":free,"cpu_threads":os.cpu_count() or 1,"torch":torch.__version__,"cuda":torch.version.cuda}

def allocate(cfg,hw):
    cfg=validate_config(cfg);detected={g["index"]:g for g in hw["gpus"]}
    selected=sorted(detected) if cfg["gpus"]=="auto" else cfg["gpus"]
    if any(i not in detected for i in selected):raise ValueError("Un GPU sélectionné n'est pas détecté par PyTorch CUDA.")
    devices=[(f"cuda:{i}",f"GPU-{i}",detected[i]) for i in selected]
    if cfg["cpu"]:devices.append(("cpu","CPU",None))
    if not 1<=len(devices)<=MAX_WORKERS:raise ValueError("1 à 16 ressources détectées ; sélectionne CPU si aucun CUDA.")
    # Ne pas compter la RAM hôte plusieurs fois. Réserve système puis partage
    # conservateur entre processus de chargement, même si les stages sont séquentiels.
    host_budget=max(0,min(float(hw["ram_free_gib"])-2,cfg["ram_gib"] or float(hw["ram_free_gib"])))
    if host_budget<len(devices)*1.5:raise ValueError("RAM hôte libre insuffisante pour isoler les processus du rig.")
    per=host_budget/len(devices)
    total_threads=cfg["cpu_threads"] or int(hw["cpu_threads"])
    total_threads=min(total_threads,int(hw["cpu_threads"]))
    if total_threads<len(devices):raise ValueError("Autorise au moins un thread CPU par processus.")
    result=[]
    for slot,(device,tag,g) in enumerate(devices):
        vram=min(g["free_gib"],cfg["vram_gib"] or g["free_gib"]) if g else 0
        if g and vram<2:raise ValueError(f"{g['name']} : VRAM libre trop faible ; désélectionne ce GPU.")
        result.append({"name":f"{cfg['name']} {tag}","slot":slot,"tag":tag,"device":device,
                       "gpu":g["name"] if g else "CPU","port":cfg["port"]+(g["index"] if g else 64),
                       "ram_gib":math.floor(per*100)/100,"vram_gib":round(vram,3),
                       "cpu_threads":total_threads//len(devices)+(slot<total_threads%len(devices)),"role":cfg["role"]})
    return result

def telemetry():
    """Lecture seule de nvidia-smi : aucune modification électrique/ventilateur."""
    query="index,name,memory.used,memory.total,utilization.gpu,temperature.gpu,power.draw,pcie.link.gen.current,pcie.link.width.current"
    try:
        p=subprocess.run(["nvidia-smi","--query-gpu="+query,"--format=csv,noheader,nounits"],capture_output=True,text=True,errors="replace",timeout=5,
                         creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if p.returncode:return []
        result=[]
        for row in csv.reader(p.stdout.splitlines()):
            if len(row)!=9:continue
            def number(s):
                try:return float(s.strip())
                except ValueError:return None
            result.append({"index":int(row[0]),"name":row[1].strip(),"vram_used_mib":number(row[2]),"vram_total_mib":number(row[3]),
                           "utilization_pct":number(row[4]),"temperature_c":number(row[5]),"power_w":number(row[6]),
                           "pcie_gen":number(row[7]),"pcie_width":number(row[8])})
        return result
    except (OSError,ValueError,subprocess.TimeoutExpired):return []
def status(root):
    try:
        r=json.loads((Path(root)/"rig_status.json").read_text(encoding="utf-8"))
        if time.time()-r.get("heartbeat",0)>30:r["running"]=False;r["message"]="Superviseur arrêté ou non joignable."
        return r
    except (OSError,ValueError):return {"running":False,"workers":[],"telemetry":[],"message":"Rig non démarré."}
def merge_registry(registry,rows,client=rpc):
    """Import atomique seulement après authentification réussie de chaque identité."""
    registry=Path(registry);existing=read_nodes(registry) if registry.exists() else []
    # Pas de substitution silencieuse des secrets ou empreintes d'un nœud inscrit.
    byid={r["id"]:r for r in existing}
    if not isinstance(rows,list) or len(rows)>MAX_WORKERS:raise ValueError("Manifeste rig invalide.")
    fresh=[]
    for row in rows:
        n=validate_node(row)
        if not private_ip(n["host"]):raise ValueError("Réseau privé seulement.")
        if n["id"] in byid:
            old=byid[n["id"]]
            if any(old[k]!=n[k] for k in ("url","fingerprint","token")):raise ValueError("Identité existante différente : retire-la explicitement avant réinscription.")
        h=client(n,"health",{})
        if not isinstance(h.get("manifest"),dict):raise ValueError("Nœud Atlas neuronal non reconnu.")
        byid[n["id"]]=n;fresh.append({"name":n["name"],"device":h["device"],"model":h["manifest"].get("arch")})
    if len(byid)>MAX_CLUSTER:raise ValueError("Limite de 32 nœuds dépassée.")
    if len({r["url"] for r in byid.values()})!=len(byid):raise ValueError("Deux identités désignent la même adresse.")
    secure_write(registry,json.dumps([{k:r[k] for k in ("name","url","id","fingerprint","token")} for r in byid.values()],ensure_ascii=False,indent=2).encode())
    return fresh

def child_main(base,manifest,bind,allocation,identity_dir,stop,ready):
    offline()
    import torch
    torch.set_num_threads(allocation["cpu_threads"])
    if allocation["device"].startswith("cuda:"):torch.cuda.set_device(int(allocation["device"].split(":")[1]))
    ident,crt,key=setup(identity_dir)
    node_limits=validate_limits({**allocation,"offload":False,"model_root":""})
    probe=lambda:probe_limits(allocation["device"],node_limits,base)
    service=StageService(base,allocation["device"],manifest=manifest,probe=probe)
    with StageServer((bind,allocation["port"]),service,ident,server_context(crt,key)) as server:
        server.timeout=1
        ready.set()
        while not stop.is_set():server.handle_request()

class Supervisor:
    def __init__(self,root,cfg,alloc,base,manifest,context=None):
        self.root=Path(root);self.cfg=cfg;self.alloc=alloc;self.base=Path(base);self.manifest=manifest
        self.ctx=context or mp.get_context("spawn")
        self.stop=self.ctx.Event();self.children=[];self.rows=[]
        self.root.mkdir(parents=True,exist_ok=True)
        for a in alloc:
            identity_dir=self.root/"rig_identities"/a["tag"]
            ident,_,_=setup(identity_dir)
            self.rows.append({"name":a["name"],"url":f"https://{cfg['bind']}:{a['port']}",**{k:ident[k] for k in ("id","token","fingerprint")}})
            self.children.append({"allocation":a,"identity_dir":identity_dir,"process":None,"ready":None,"restarts":0,"last_start":0})
        if len({r["id"] for r in self.rows})!=len(self.rows):raise RuntimeError("Identités du rig dupliquées.")
        secure_write(self.root/"rig_nodes_PRIVATE.json",json.dumps(self.rows,ensure_ascii=False,indent=2).encode())
    def start_one(self,c):
        c["ready"]=self.ctx.Event()
        p=self.ctx.Process(target=child_main,args=(self.base,self.manifest,self.cfg["bind"],c["allocation"],c["identity_dir"],self.stop,c["ready"]),name=c["allocation"]["name"])
        p.start();c["process"]=p;c["last_start"]=time.monotonic()
    def start(self):
        for c in self.children:self.start_one(c)
    def publish(self,running=True,message=""):
        rows=[]
        for c in self.children:
            p=c["process"];rows.append({**c["allocation"],"online":bool(p and p.is_alive() and c["ready"].is_set()),
                                        "pid":p.pid if p else None,"restarts":c["restarts"],"exitcode":p.exitcode if p else None})
        secure_write(self.root/"rig_status.json",json.dumps({"running":running,"heartbeat":time.time(),"message":message,
                     "model":self.cfg["base"],"workers":rows,"telemetry":telemetry()},ensure_ascii=False,indent=2).encode())
    def wait_ready(self,timeout=120):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            if all(c["ready"].is_set() and c["process"].is_alive() for c in self.children):return
            if any(c["process"].exitcode is not None for c in self.children):raise RuntimeError("Un processus nœud a échoué. Vérifie le terminal, ports et GPU.")
            self.publish(message="Démarrage des nœuds...")
            self.stop.wait(2)
        raise TimeoutError("Démarrage des nœuds trop long.")
    def monitor(self):
        while not self.stop.wait(5):
            for c in self.children:
                p=c["process"]
                if p and not p.is_alive() and c["restarts"]<3 and time.monotonic()-c["last_start"]>=30:
                    p.join(timeout=0);c["restarts"]+=1;self.start_one(c)
            self.publish(message="Rig actif. Les nœuds arrêtés sont relancés au plus trois fois.")
    def close(self):
        self.stop.set()
        for c in self.children:
            p=c["process"]
            if p:
                p.join(timeout=3)
                if p.is_alive():p.terminate();p.join(timeout=3)
        self.publish(False,"Rig arrêté.")

def edit(root):
    cfg=get_config(root)
    def get(label,key):return input(f"{label} [{cfg[key]}] : ").strip() or str(cfg[key])
    cfg["name"]=get("Nom du rig","name");cfg["bind"]=get("IPv4 LAN/VPN (127.0.0.1 si PC seul)","bind")
    cfg["base"]=get("Modèle mini/light/medium/large/moe/max/native","base")
    cfg["port"]=int(get("Premier port","port"))
    s=input("Indices CUDA séparés par des virgules, auto pour tous, aucun pour CPU seul [auto] : ").strip() or "auto"
    cfg["gpus"]="auto" if s=="auto" else [] if s=="aucun" else [int(x) for x in s.split(",")]
    cfg["cpu"]=input("Ajouter un nœud CPU en plus ? [o/N] ").strip().lower()=="o"
    for label,key in (("RAM hôte totale autorisée Gio (0=auto)","ram_gib"),("VRAM max par GPU Gio (0=auto)","vram_gib"),("Threads CPU du rig (0=auto)","cpu_threads")):
        cfg[key]=int(get(label,key)) if key=="cpu_threads" else float(get(label,key))
    cfg["model_root"]=input("Dossier neuronal (vide = défaut local) : ").strip()
    cfg["role"]=input("Rôle layers ou experts [layers] : ").strip() or "layers"
    print(json.dumps(save_config(root,cfg),ensure_ascii=False,indent=2))

def main():
    parser=argparse.ArgumentParser(description="Atlas Rig multi-GPU — ferme locale")
    parser.add_argument("command",choices=["configure","inventory","plan","start","import","status"])
    parser.add_argument("--data-dir",type=Path,default=DATA);parser.add_argument("--manifest",type=Path)
    parser.add_argument("--register-local",action="store_true");args=parser.parse_args()
    root=args.data_dir
    if args.command=="configure":edit(root);return
    if args.command=="status":print(json.dumps(status(root),ensure_ascii=False,indent=2));return
    if args.command=="import":
        path=args.manifest or Path(input("Chemin du manifeste privé du rig : ").strip().strip('"'))
        rows=json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(rows,list) or not rows or len(rows)>MAX_WORKERS:raise ValueError("Manifeste rig invalide.")
        print("Identités :")
        for r in rows:print(r["name"],r["url"],r["fingerprint"])
        if input("As-tu vérifié les empreintes directement sur ton rig ? [o/N] ").strip().lower()!="o":return
        print(json.dumps(merge_registry(root/"noeuds_modele.json",rows),ensure_ascii=False,indent=2));return
    offline()
    hw=inventory()
    if args.command=="inventory":print(json.dumps({**hw,"telemetry":telemetry()},ensure_ascii=False,indent=2));return
    cfg=get_config(root);alloc=allocate(cfg,hw)
    print(json.dumps({"rig":cfg["name"],"allocations":alloc},ensure_ascii=False,indent=2),flush=True)
    if args.command=="plan":return
    if status(root).get("running"):raise ValueError("Un superviseur paraît déjà actif. Ferme-le d'abord.")
    if input("Démarrer ces nœuds sur ton réseau privé de confiance ? [o/N] ").strip().lower()!="o":return
    fallback=read_limits(root)["model_root"]
    base=base_folder(Path(cfg["model_root"] or fallback or root/"neuronal"),cfg["base"])
    print("Vérification complète du checkpoint une seule fois pour ce rig...",flush=True)
    manifest=checkpoint(base)
    sup=Supervisor(root,cfg,alloc,base,manifest)
    try:
        sup.start();sup.wait_ready()
        print("Rig prêt. Empreintes publiques :")
        for r in sup.rows:print(r["name"],r["url"],r["fingerprint"])
        print("Manifeste privé (contient les secrets) :",root/"rig_nodes_PRIVATE.json",flush=True)
        if args.register_local and input("Inscrire les identités de ce rig dans le coordinateur local ? [o/N] ").strip().lower()=="o":
            merge_registry(root/"noeuds_modele.json",sup.rows);print("Inscription locale vérifiée.")
        sup.monitor()
    except KeyboardInterrupt:pass
    finally:sup.close()

if __name__=="__main__":
    mp.freeze_support()
    try:main()
    except Exception as exc:raise SystemExit("Atlas Rig : "+str(exc))
