"""Orchestrateur résilient : reconfiguration aux frontières de requête, LoRA planifiée."""
import hashlib
import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from .worker import secure_write
from .brain_config import power_on_ac
from .pipeline_plan import checkpoint,public_manifest,adaptive_plan,distribute_experts,remove_experts
from .pipeline import Pipeline,rpc,read_nodes,train
from .pipeline_bridge import serve,bridge_alive

DEFAULT={"auto_train":False,"idle_minutes":15,"interval_hours":24,"min_new":5,"steps":20,"auto_activate":True}
def validate(data):
    result={k:int(data.get(k,DEFAULT[k])) for k in ("idle_minutes","interval_hours","min_new","steps")}
    if not 1<=result["idle_minutes"]<=1440 or not 1<=result["interval_hours"]<=168 or not 1<=result["min_new"]<=200 or not 1<=result["steps"]<=200:raise ValueError("Réglages de planification invalides.")
    return {**result,"auto_train":data.get("auto_train") is True,"auto_activate":data.get("auto_activate") is True}
def read_config(root):
    try:return validate(json.loads((Path(root)/"managed_config.json").read_text(encoding="utf-8")))
    except FileNotFoundError:return dict(DEFAULT)
def save_config(root,data):
    r=validate(data);secure_write(Path(root)/"managed_config.json",json.dumps(r,ensure_ascii=False,indent=2).encode());return r
def read_status(root):
    try:
        r=json.loads((Path(root)/"managed_status.json").read_text(encoding="utf-8"))
        if time.time()-r.get("heartbeat",0)>(1800 if r.get("training") else 120):r["ready"]=False;r["training"]=False;r["message"]="Coordinateur arrêté ou en chargement."
        return r
    except (OSError,ValueError):return {"ready":False,"message":"Coordinateur automatique non démarré."}
def due(config,history,snap,idle_seconds,now):
    if not config["auto_train"] or idle_seconds<config["idle_minutes"]*60 or now-history.get("attempt",0)<config["interval_hours"]*3600:return False
    if len(snap["train"])<20 or len(snap["valid"])<5:return False
    return snap["digest"]!=history.get("digest") and len(snap["train"])+len(snap["valid"])>=history.get("count",0)+config["min_new"]

class Managed:
    def __init__(self,args,base,client=rpc,manifest=None):
        self.args=args;self.base=Path(base);self.root=Path(args.atlas_data);self.root.mkdir(parents=True,exist_ok=True)
        self.m=manifest or checkpoint(base);self.client=client;self.pipe=None;self.shards=[];self.lock=threading.RLock()
        self.stop=threading.Event();self.last_activity=time.monotonic();self.known=();self.status_data={};self.training=False;self.message="Initialisation."
        self.versions=self.root/"distributed_versions";self.versions.mkdir(exist_ok=True)
        self.statefile=self.root/f"managed_{args.base}_{args.dtype}.json";self.history={}
        try:self.history=json.loads(self.statefile.read_text())
        except (OSError,ValueError):pass
        self.thread=None
    def write_state(self):secure_write(self.statefile,json.dumps(self.history,ensure_ascii=False,indent=2).encode())
    def active(self):
        rid=self.history.get("active","")
        if not isinstance(rid,str) or len(rid)!=32 or any(c not in "0123456789abcdef" for c in rid):return None
        p=self.versions/rid
        return p if (p/"manifest.json").is_file() else None
    def status(self):
        pipe=self.pipe
        return {"ready":pipe is not None and not self.training,"training":self.training,"message":self.message,
                "nodes":self.status_data.get("nodes",[]),"stages":self.shards,"heartbeat":time.time(),"active_adapter":self.history.get("active"),
                "last_attempt":self.history.get("attempt",0),"evaluation":self.history.get("evaluation"),"precision":self.args.dtype,"base":self.args.base,"expert_count":sum(len(pairs) for _,pairs in pipe.expert_assign) if pipe else 0}
    def publish(self):
        try:secure_write(self.root/"managed_status.json",json.dumps(self.status(),ensure_ascii=False,indent=2).encode())
        except OSError:pass
    def probe(self,include_owned=True):
        nodes=read_nodes(self.args.nodes)
        owned=hashlib.sha256(self.pipe.sid.encode()).hexdigest() if self.pipe and include_owned else None
        def one(n):
            try:
                started=time.perf_counter();h=self.client(n,"health",{});latency=round((time.perf_counter()-started)*1000,1)
                if h["manifest"]!=public_manifest(self.m):raise ValueError("Poids ou version différents.")
                if h.get("busy") and (not owned or h.get("session_tag")!=owned):raise ValueError("Réservé par un autre coordinateur.")
                return {**h,"name":n["name"]}, {"name":n["name"],"online":True,"device":h["device"],"free_gib":h["free_gib"],"offload":h.get("offload",False),"role":h.get("role","layers"),"latency_ms":latency}
            except Exception as exc:return None,{"name":n["name"],"online":False,"error":str(exc)[:240]}
        with ThreadPoolExecutor(max_workers=12) as pool:results=list(pool.map(one,nodes))
        infos,rows=zip(*results) if results else ([],[])
        self.status_data["nodes"]=list(rows)
        return nodes,list(infos)
    def release(self):
        if self.pipe:
            old=self.pipe;self.pipe=None;self.shards=[];old.close()
    def build(self,training=False):
        nodes,infos=self.probe(False)
        if self.active():
            infos=[h if h and not h.get("offload") else None for h in infos]
        assigned=distribute_experts(self.m,infos,self.args.dtype) if not training and not self.active() else {}
        adjusted=remove_experts(self.m,[tuple(p) for pairs in assigned.values() for p in pairs]) if assigned else self.m
        main=[h if h and h.get("role","layers")=="layers" else None for h in infos]
        indices,shards=adaptive_plan(adjusted,main,self.args.dtype,training)
        pipe=Pipeline(self.base,[nodes[i] for i in indices],self.args.dtype,training,client=self.client,manifest=self.m)
        pipe.lease=True;pipe.shards=shards;pipe.expert_assign=[(nodes[i],pairs) for i,pairs in assigned.items()]
        try:
            pipe.start()
            if self.active():pipe.restore(self.active())
            return pipe
        except BaseException:pipe.close();raise
    def ensure(self,force=False):
        nodes,infos=self.probe()
        signature=tuple(sorted((n["id"],h["device"],bool(h.get("offload")),h.get("role","layers")) for n,h in zip(nodes,infos) if h and self.args.dtype in h["dtypes"]))
        if self.pipe and signature==self.known and not force:
            try:
                self.pipe.ping_all()
                return
            except Exception:pass
        self.release();self.message="Redistribution des couches...";self.publish()
        self.pipe=self.build();self.shards=self.pipe.shards;self.known=signature
        self.message="Modèle réparti prêt."
    def generate(self,messages,max_new=64,json_mode=False):
        if not self.lock.acquire(False):raise ValueError("Cluster occupé (redistribution ou apprentissage). Réessaie après le cycle.")
        self.last_activity=time.monotonic()
        try:
            self.ensure()
            try:return self.pipe.generate(messages,max_new,json_mode)
            except ValueError:raise
            except Exception:
                # Aucune sortie partielle retournée, reconstruction puis un seul nouvel essai.
                self.release();self.ensure(force=True)
                try:return self.pipe.generate(messages,max_new,json_mode)
                except Exception:self.release();raise
        finally:self.last_activity=time.monotonic();self.publish();self.lock.release()
    def generate_many(self,requests,workers=3):
        if not self.lock.acquire(False):raise ValueError("Cluster occupé.")
        try:self.ensure();return self.pipe.generate_many(requests,workers)
        finally:self.last_activity=time.monotonic();self.publish();self.lock.release()
    def snapshot(self):
        from .memory import Memory
        from .experience import Experience
        db=self.root/"atlas.sqlite3"
        if not db.is_file():return None
        return Experience(Memory(db)).snapshot()
    def memory_request(self):
        """v0.10.0 : demande « Entraîner avec ma mémoire » déposée par l'application (un seul fichier, lu puis supprimé)."""
        p=self.root/"managed_memory_request.json"
        if not p.is_file():return None
        try:req=json.loads(p.read_text(encoding="utf-8"))
        except (OSError,ValueError):req=None
        p.unlink(missing_ok=True)
        if not isinstance(req,dict):return None
        from .memory import Memory
        from .memory_training import build
        db=self.root/"atlas.sqlite3"
        if not db.is_file():return None
        snap=build(Memory(db),req.get("selection"))
        steps=int(req.get("steps",20)) if str(req.get("steps","")).isdigit() else 20
        return (snap,max(1,min(200,steps))) if snap["ready"] else None
    def learn_if_due(self):
        cfg=read_config(self.root)
        if self.args.dtype=="int4" or power_on_ac() is False:return
        request=self.memory_request()
        if request:
            snap,steps=request;self.message="LoRA distribuée avec ta mémoire ; chat partagé suspendu."
            self._cycle(cfg,snap,steps,memory=True);return
        if not cfg["auto_train"]:return
        if time.monotonic()-self.last_activity<cfg["idle_minutes"]*60 or time.time()-self.history.get("attempt",0)<cfg["interval_hours"]*3600:return
        snap=self.snapshot()
        if not snap or not due(cfg,self.history,snap,time.monotonic()-self.last_activity,time.time()):return
        self.message="LoRA distribuée en arrière-plan ; chat partagé suspendu."
        self._cycle(cfg,snap,cfg["steps"])
    def _cycle(self,cfg,snap,steps,memory=False):
        self.history["attempt"]=time.time();self.write_state()
        message=self.message
        self.release();self.training=True;self.message=message;self.publish()
        pipe=None
        try:
            pipe=self.build(training=True);rid=uuid.uuid4().hex;out=self.versions/rid
            def cancelled():
                self.publish()
                return self.stop.is_set() or power_on_ac() is False or (not memory and not read_config(self.root)["auto_train"])
            result=train(pipe,{**snap,"train":snap["train"][-256:],"valid":snap["valid"][:64]},out,steps,cancel=cancelled)
            if memory:self.history.update(memory_digest=snap["digest"],evaluation=result)
            else:self.history.update(digest=snap["digest"],count=len(snap["train"])+len(snap["valid"]),evaluation=result)
            if result["accepted"] and cfg["auto_activate"] and not cancelled():self.history["active"]=rid
            self.message=("Cycle mémoire validé et conservé." if memory else "Cycle validé et conservé.") if result["accepted"] else "Candidat refusé ; précédent modèle conservé."
            self.write_state()
        except Exception as exc:self.message="Cycle interrompu : "+str(exc)[:300]
        finally:
            if pipe:pipe.close()
            self.training=False;self.known=();self.publish()
    def tick(self):
        if not self.lock.acquire(False):return
        try:
            try:self.learn_if_due();self.ensure()
            except Exception as exc:self.release();self.message=str(exc)[:500]
            self.publish()
        finally:self.lock.release()
    def loop(self):
        while not self.stop.is_set():
            self.tick()
            self.stop.wait(30)
    def start(self):
        self.thread=threading.Thread(target=self.loop,daemon=True);self.thread.start()
    def close(self):
        self.stop.set()
        if self.thread:self.thread.join(timeout=2)
        if self.lock.acquire(timeout=3):
            try:self.release();self.message="Coordinateur arrêté.";self.publish()
            finally:self.lock.release()

def run_managed(args,base):
    print("Vérification complète du checkpoint. Seuls les nœuds déjà authentifiés sont utilisés.",flush=True)
    if input("Activer la répartition automatique sur tes PC de confiance ? [o/N] ").strip().lower()!="o":return
    if bridge_alive(args.atlas_data):raise ValueError("Un coordinateur/pont est déjà actif.")
    manager=Managed(args,base);manager.start()
    try:serve(manager,args.atlas_data,args.base)
    finally:manager.close()
