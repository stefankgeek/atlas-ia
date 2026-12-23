"""Atlas-MoE : orchestrateur du même modèle réparti, TLS local/VPN et LoRA distribué."""
import argparse
import base64
import hashlib
import hmac
import http.client
import ipaddress
import json
import math
import os
import secrets
import ssl
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from .worker import setup,server_context,secure_write
from .cluster import validate_node
from .pipeline_plan import checkpoint,public_manifest,plan,MAX_SEQ
from .brain_config import BRAINS,IDENTITY,base_folder
from .resources import memory_info

DATA=Path(os.getenv("LOCALAPPDATA",Path.home()/".local/share"))/"Atlas IA Local"
MAX_BODY=48*1024**2
PRIVATE=[ipaddress.IPv4Network(x) for x in ("127.0.0.0/8","10.0.0.0/8","172.16.0.0/12","192.168.0.0/16","100.64.0.0/10")]
def private_ip(value):
    try:return any(ipaddress.IPv4Address(value) in n for n in PRIVATE)
    except ValueError:return False

def offline():
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",TOKENIZERS_PARALLELISM="false")
def device_info(device="auto"):
    import torch
    if device=="auto":
        device=max((f"cuda:{i}" for i in range(torch.cuda.device_count())),key=lambda x:torch.cuda.mem_get_info(int(x.split(":")[1]))[0],default="cpu")
    if device=="cpu":
        _,free=memory_info();return {"device":"cpu","free_gib":free,"dtypes":["fp32","bf16"]}
    if not device.startswith("cuda:"):raise ValueError("Périphérique attendu : auto, cpu ou cuda:0.")
    idx=int(device.split(":")[1]);torch.cuda.set_device(idx)
    free,total=torch.cuda.mem_get_info(idx)
    return {"device":device,"free_gib":free/1024**3,"total_gib":total/1024**3,
            "dtypes":["fp32","bf16"] if torch.cuda.is_bf16_supported() else ["fp32"]}

class StageService:
    def __init__(self,base,device,manifest=None,factory=None,probe=None):
        self.base=base;self.device=device;self.m=manifest or checkpoint(base)
        self.stage=None;self.session=None;self.expire=0
        if factory is None:
            from .pipeline_stage import Stage
            factory=Stage
        self.factory=factory;self.probe=probe or (lambda:device_info(device))
    def dispatch(self,action,data):
        if self.session and self.expire and time.monotonic()>self.expire:
            self.stage=None;self.session=None;self.expire=0
            import gc
            gc.collect()
            try:
                import torch
                if torch.cuda.is_available():torch.cuda.empty_cache()
            except ImportError:pass
        if action=="health":return {"manifest":public_manifest(self.m),"busy":self.session is not None,"session_tag":hashlib.sha256(self.session.encode()).hexdigest() if self.session else "",**self.probe()}
        sid=data.get("session")
        if not isinstance(sid,str) or len(sid)!=48:raise ValueError("Session invalide.")
        if action=="expert_load":
            if self.session is not None:raise ValueError("Nœud réservé.")
            if data["fingerprint"]!=self.m["fingerprint"]:raise ValueError("Checkpoint différent.")
            info=self.probe()
            if info.get("role")!="experts":raise ValueError("Ce nœud n'est pas dédié aux experts.")
            from .expert_stage import ExpertStore
            self.stage=ExpertStore(self.base,self.m,data["pairs"],info,data["dtype"]);self.session=sid;self.expire=time.monotonic()+1800
            return {"loaded":True}
        if action=="load":
            if self.session is not None:raise ValueError("Nœud déjà réservé. Fermer l'ancienne session ou redémarrer.")
            if data["fingerprint"]!=self.m["fingerprint"]:raise ValueError("Checkpoint différent.")
            a,b=data["start"],data["end"]
            if type(a)!=int or type(b)!=int or not 0<=a<b<=len(self.m["layers"]):raise ValueError("Intervalle invalide.")
            info=self.probe();training=data.get("training") is True
            dtype=data["dtype"]
            from .pipeline_plan import stage_fits,remove_experts
            if info.get("role")=="experts":raise ValueError("Nœud réservé aux experts individuels.")
            remote={}
            if data.get("remote"):
                if training or dtype=="int4":raise ValueError("Experts distants : inférence BF16/FP32.")
                from .expert_stage import validate_remote
                remote=validate_remote(self.m,data["remote"],a,b)
            adjusted=remove_experts(self.m,list(remote)) if remote else self.m
            if not stage_fits(adjusted,info,a,b,dtype,training):raise ValueError("Mémoire ou précision insuffisante.")
            kw={}
            if info.get("offload"):kw["offload"]=True
            if remote:kw.update(remote=remote,session=sid)
            self.stage=self.factory(self.base,self.m,a,b,info["device"],dtype,training,**kw)
            self.session=sid;self.expire=time.monotonic()+1800 if data.get("lease") is True else 0
            return {"loaded":True}
        if self.session is None or not hmac.compare_digest(sid,self.session):raise ValueError("Session non réservée.")
        if self.expire:self.expire=time.monotonic()+1800
        if action=="ping":return {"ok":True}
        s=self.stage
        if action=="release":
            self.stage=None;self.session=None;self.expire=0;del s
            import gc
            gc.collect()
            try:
                import torch
                if torch.cuda.is_available():torch.cuda.empty_cache()
            except ImportError:pass
            return {"released":True}
        if action in ("forward","expert_forward"):return s.forward(data)
        if action=="backward":return s.backward(data)
        if action=="step":s.step();return {"ok":True}
        if action=="export":return s.export()
        if action=="restore":s.restore(data);return {"ok":True}
        raise ValueError("Action non autorisée.")

class StageHandler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send_json(self,status,data):
        body=json.dumps(data,ensure_ascii=False,allow_nan=False).encode()
        self.send_response(status);self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store");self.end_headers()
        try:self.wfile.write(body)
        except OSError:pass
    def do_POST(self):
        ident=self.server.identity
        if not hmac.compare_digest(self.headers.get("X-Atlas-Id",""),ident["id"]) or not hmac.compare_digest(self.headers.get("Authorization",""),"Bearer "+ident["token"]):
            self.send_json(401,{"error":"Non autorisé."});return
        if self.path not in ("/health","/load","/forward","/backward","/step","/export","/restore","/release","/ping","/expert_load","/expert_forward"):
            self.send_json(404,{"error":"Action inconnue."});return
        try:
            n=int(self.headers.get("Content-Length",0))
            if not 0<n<=MAX_BODY or self.headers.get("Content-Type")!="application/json":raise ValueError("Taille ou type invalide.")
            obj=json.loads(self.rfile.read(n))
            if not isinstance(obj,dict):raise ValueError("Objet JSON attendu.")
            self.send_json(200,self.server.service.dispatch(self.path[1:],obj))
        except Exception as exc:self.send_json(400,{"error":str(exc)[:800]})

class StageServer(HTTPServer):
    allow_reuse_address=True
    def __init__(self,address,service,identity,tls):
        super().__init__(address,StageHandler);self.service=service;self.identity=identity;self.tls=tls
    def get_request(self):
        conn,addr=super().get_request();conn.settimeout(8)
        try:
            wrapped=self.tls.wrap_socket(conn,server_side=True);wrapped.settimeout(60);return wrapped,addr
        except Exception:conn.close();raise
    def handle_error(self,request,address):
        if isinstance(sys.exc_info()[1],(ConnectionError,ssl.SSLError,TimeoutError)):return
        super().handle_error(request,address)

def rpc(node,action,data=None):
    if not private_ip(node["host"]):raise ValueError("Adresse IPv4 privée/VPN obligatoire.")
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT);ctx.check_hostname=False;ctx.verify_mode=ssl.CERT_NONE
    ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    conn=http.client.HTTPSConnection(node["host"],node["port"],context=ctx,timeout=7 if action in ("health","ping","release") else 900)
    try:
        conn.connect()
        if not hmac.compare_digest(hashlib.sha256(conn.sock.getpeercert(binary_form=True)).hexdigest(),node["fingerprint"]):
            raise RuntimeError("Empreinte TLS incorrecte ; aucun identifiant envoyé.")
        raw=json.dumps(data or {},ensure_ascii=False,allow_nan=False).encode()
        if len(raw)>MAX_BODY:raise ValueError("Requête trop grande.")
        conn.request("POST","/"+action,body=raw,headers={"X-Atlas-Id":node["id"],"Authorization":"Bearer "+node["token"],"Content-Type":"application/json"})
        response=conn.getresponse();body=response.read(MAX_BODY+1)
        if len(body)>MAX_BODY:raise ValueError("Réponse trop grande.")
        obj=json.loads(body)
        if response.status!=200:raise RuntimeError(f"{node['name']}: {obj.get('error','Erreur réseau')}")
        return obj
    finally:conn.close()

class Pipeline:
    def __init__(self,base,nodes,dtype="bf16",training=False,client=rpc,manifest=None):
        self.base=Path(base);self.m=manifest or checkpoint(base);self.nodes=nodes;self.dtype=dtype;self.training=training
        self.client=client;self.sid=secrets.token_hex(24);self.loaded=[];self.shards=[];self.tok=None;self.lease=False;self.expert_assign=[];self.expert_loaded=[]
    def call(self,i,action,**kw):return self.client(self.nodes[i],action,{"session":self.sid,**kw})
    def planning(self,adapter=None):
        infos=[]
        if len({n["id"] for n in self.nodes})!=len(self.nodes):raise ValueError("Chaque machine doit avoir sa propre identité.")
        for n in self.nodes:
            h=self.client(n,"health",{})
            if h["manifest"]!=public_manifest(self.m):raise ValueError("Checkpoint / révision différent sur "+n["name"])
            if h["busy"]:raise ValueError(n["name"]+" est réservé.")
            infos.append({**h,"name":n["name"]})
        if adapter:
            from .pipeline_plan import stage_bytes,GIB
            saved=json.loads((Path(adapter)/"manifest.json").read_text())
            if saved["model"]!=self.m["fingerprint"] or saved["dtype"]!=self.dtype or not saved["validation"]["accepted"]:raise ValueError("Adaptateur incompatible ou non validé.")
            rows=saved["shards"];cursor=0
            if len(rows)!=len(infos):raise ValueError("Nombre de nœuds différent de l'adaptateur.")
            shards=[]
            for i,(r,h) in enumerate(zip(rows,infos)):
                a,b=r["start"],r["end"]
                if a!=cursor or not a<b<=len(self.m["layers"]):raise ValueError("Découpage de l'adaptateur invalide.")
                cursor=b
                budget=max(0,(h["free_gib"]-(3 if self.training else 1.5))*(.60 if self.training else .82)*GIB)
                need=stage_bytes(self.m,a,b,self.dtype)
                if self.dtype not in h["dtypes"] or need>budget:raise ValueError("Mémoire insuffisante pour restaurer le stage "+str(i))
                shards.append({"index":i,"name":h["name"],"start":a,"end":b,"weight_gib":round(need/GIB,3),"budget_gib":round(budget/GIB,3),"device":h["device"]})
            if cursor!=len(self.m["layers"]):raise ValueError("Découpage incomplet.")
            self.shards=shards
        else:self.shards=plan(self.m,infos,self.dtype,self.training)
        return self.shards
    def start(self):
        if not self.shards:self.planning()
        try:
            for n,pairs in self.expert_assign:
                self.expert_loaded.append(n)
                self.client(n,"expert_load",{"session":self.sid,"fingerprint":self.m["fingerprint"],"dtype":self.dtype,"pairs":pairs})
            for i,shard in enumerate(self.shards):
                self.loaded.append(i) # même si la confirmation réseau est perdue, tenter release
                remote=[]
                for n,pairs in self.expert_assign:
                    local=[pair for pair in pairs if shard["start"]<=pair[0]<shard["end"]]
                    if local:remote.append({"node":n,"pairs":local})
                self.call(i,"load",fingerprint=self.m["fingerprint"],start=shard["start"],end=shard["end"],dtype=self.dtype,training=self.training,lease=self.lease,remote=remote)
        except BaseException:self.close();raise
        return self
    def close(self):
        for i in reversed(self.loaded):
            try:self.call(i,"release")
            except Exception as exc:print("Libération non confirmée (redémarrer ce nœud si nécessaire) :",exc,file=sys.stderr)
        self.loaded=[]
        for n in reversed(self.expert_loaded):
            try:self.client(n,"release",{"session":self.sid})
            except Exception:pass
        self.expert_loaded=[]
    def ping_all(self):
        for i in range(len(self.nodes)):self.call(i,"ping")
        for n in self.expert_loaded:self.client(n,"ping",{"session":self.sid})
    def __enter__(self):return self.start()
    def __exit__(self,*args):self.close()
    def pass_once(self,ids,mode="infer",labels=None):
        if len(self.loaded)!=len(self.nodes):raise RuntimeError("Pipeline incomplet.")
        data={"ids":ids}
        for i in range(len(self.nodes)):
            if i==len(self.nodes)-1 and mode!="infer":data["labels"]=labels
            result=self.call(i,"forward",mode=mode,**data)
            if i<len(self.nodes)-1:data={"activation":result["activation"]}
        if mode=="train":
            grad=result["gradient"]
            for i in range(len(self.nodes)-2,-1,-1):
                r=self.call(i,"backward",gradient=grad)
                if i:grad=r["gradient"]
            # Tous les gradients sont calculés AVANT la mise à jour des poids.
            # Si un step échoue, le candidat entier est abandonné par le context manager.
            for i in range(len(self.nodes)):self.call(i,"step")
        return result
    def generate_many(self,requests,workers=3):
        if self.training:raise ValueError("Pipeline concurrent réservé à l'inférence.")
        if not isinstance(requests,list) or not 1<=len(requests)<=8:raise ValueError("Lot de 1 à 8 demandes.")
        from concurrent.futures import ThreadPoolExecutor
        self.tokenizer()
        def run(row):return self.generate(row["messages"],row.get("predict",64),row.get("json_mode",False) is True)
        started=time.perf_counter()
        with ThreadPoolExecutor(max_workers=min(4,max(1,int(workers)))) as pool:rows=list(pool.map(run,requests))
        total=sum(r["tokens"] for r in rows)
        return {"results":rows,"aggregate_tokens_per_sec":round(total/max(.001,time.perf_counter()-started),3)}
    def tokenizer(self):
        if self.tok is None:
            from transformers import AutoTokenizer
            self.tok=AutoTokenizer.from_pretrained(str(self.base),local_files_only=True,trust_remote_code=False)
        return self.tok
    def generate(self,messages,max_new=64,json_mode=False):
        tok=self.tokenizer();msgs=[dict(m) for m in messages]
        if not msgs or msgs[0]["role"]!="system":msgs.insert(0,{"role":"system","content":IDENTITY})
        if json_mode:msgs[0]["content"]+="\nRetourne exclusivement un objet JSON valide."
        ids=tok.encode(tok.apply_chat_template(msgs,tokenize=False,add_generation_prompt=True,enable_thinking=False),add_special_tokens=False)
        max_new=max(1,min(256,int(max_new)))
        if len(ids)+max_new>MAX_SEQ:raise ValueError("Contexte de prototype limité à 1024 tokens (entrée + sortie). Réduis le prompt ou la taille de réponse.")
        stop={tok.eos_token_id}
        for s in ("<|im_end|>","<|endoftext|>"):
            v=tok.convert_tokens_to_ids(s)
            if v is not None and v!=tok.unk_token_id:stop.add(v)
        started=time.perf_counter();out=[]
        for _ in range(max_new):
            token=self.pass_once(ids+out)["token"];out.append(token)
            if token in stop:break
        return {"answer":tok.decode(out,skip_special_tokens=True).strip(),"tokens":len(out),"tokens_per_sec":round(len(out)/max(.001,time.perf_counter()-started),3)}
    def save_candidate(self,path,report):
        path=Path(path);path.mkdir(parents=True,exist_ok=False)
        try:
            rows=[]
            for i,p in enumerate(self.shards):
                raw=base64.b64decode(self.call(i,"export")["adapter"],validate=True)
                name=f"stage-{i}.safetensors";secure_write(path/name,raw)
                rows.append({"start":p["start"],"end":p["end"],"file":name,"sha256":hashlib.sha256(raw).hexdigest()})
            secure_write(path/"manifest.json",json.dumps({"model":self.m["fingerprint"],"dtype":self.dtype,"shards":rows,"validation":report},ensure_ascii=False,indent=2).encode())
        except BaseException:
            import shutil
            shutil.rmtree(path);raise
    def restore(self,path):
        from safetensors.torch import load,save
        path=Path(path);m=json.loads((path/"manifest.json").read_text())
        if m["model"]!=self.m["fingerprint"] or m["dtype"]!=self.dtype or not m["validation"]["accepted"]:raise ValueError("Candidat incompatible ou non validé.")
        values={};cursor=0
        for i,s in enumerate(m["shards"]):
            if s["file"]!=f"stage-{i}.safetensors" or s["start"]!=cursor or not s["start"]<s["end"]<=len(self.m["layers"]):raise ValueError("Manifest d'adaptateur incorrect.")
            cursor=s["end"];raw=(path/s["file"]).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=s["sha256"]:raise ValueError("Adaptateur altéré.")
            for k,v in load(raw).items():
                layer=int(k.split(".")[0])
                if not s["start"]<=layer<s["end"] or k in values:raise ValueError("Tenseur hors stage ou dupliqué.")
                values[k]=v
        if cursor!=len(self.m["layers"]):raise ValueError("Adaptateur incomplet.")
        for i,p in enumerate(self.shards):
            subset={k:v for k,v in values.items() if p["start"]<=int(k.split(".")[0])<p["end"]}
            self.call(i,"restore",adapter=base64.b64encode(save(subset)).decode("ascii"))


def train(pipe,snapshot,output,steps,cancel=None):
    def check():
        if cancel and cancel():raise InterruptedError("Cycle annulé.")
    from .experience import MIN_TRAIN,MIN_VALID,BENCH,decision,normalized_answer,valid_pair,digest_question
    from .neural_runtime import encode_example
    import random
    tok=pipe.tokenizer();seen=set()
    def encode(rows):
        out=[]
        for r in rows:
            q,a=valid_pair(r["question"],r["answer"]);key=digest_question(q)
            if key in seen:raise ValueError("Exemple dupliqué entre les jeux.")
            seen.add(key)
            x=encode_example(tok,{"question":q,"answer":a},MAX_SEQ)
            if x:out.append(x)
        return out
    tr=encode(snapshot["train"]);va=encode(snapshot["valid"])
    if len(tr)<MIN_TRAIN or len(va)<MIN_VALID:raise ValueError("Au moins 20 corrections d'entraînement et 5 de validation dans 1024 tokens.")
    def evaluate():
        weighted=0;n=0
        for ids,labels in va:
            check()
            loss=pipe.pass_once(ids,"eval",labels)["loss"];count=sum(x!=-100 for x in labels[1:]);weighted+=loss*count;n+=count
        reg=[]
        for q,a in BENCH:
            check()
            r=pipe.generate([{"role":"user","content":q}],24)
            reg.append(normalized_answer(r["answer"])==normalized_answer(a))
        return {"loss":weighted/n,"validation_count":len(va),"regression":reg}
    print("Évaluation initiale...",flush=True);before=evaluate()
    order=list(tr);rnd=random.Random(734);rnd.shuffle(order)
    for i in range(steps):
        check()
        if i and i%len(order)==0:rnd.shuffle(order)
        ids,labels=order[i%len(order)]
        r=pipe.pass_once(ids,"train",labels);print(f"Étape {i+1}/{steps} — perte {r['loss']:.4f}",flush=True)
    print("Validation indépendante...",flush=True);after=evaluate()
    verdict=decision(before,after);report={**verdict,"before":before,"after":after}
    check()
    if verdict["accepted"]:pipe.save_candidate(output,report)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if not verdict["accepted"]:print("Candidat abandonné ; poids originaux inchangés.")
    else:print("Candidat enregistré :",output,"(activation manuelle via --adapter).")
    return report

def read_nodes(path):
    rows=json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(rows,list) or len(rows)>32:raise ValueError("Liste de 32 nœuds maximum attendue.")
    result=[validate_node(r) for r in rows]
    if len({r["id"] for r in result})!=len(result):raise ValueError("Identités de nœuds dupliquées.")
    if any(not private_ip(r["host"]) for r in result):raise ValueError("Utiliser seulement des IPv4 privées ou VPN.")
    return result

def main():
    p=argparse.ArgumentParser(description="Atlas-MoE : partition neuronale locale/VPN EXPÉRIMENTALE")
    p.add_argument("command",choices=["prepare","node","register","plan","chat","serve","train","export","auto","batch"])
    p.add_argument("--base",choices=[*BRAINS,"native"],default="moe")
    p.add_argument("--root",type=Path,default=DATA/"neuronal")
    p.add_argument("--bind",default="127.0.0.1");p.add_argument("--port",type=int,default=9553)
    p.add_argument("--device",default="auto");p.add_argument("--identity-dir",type=Path,default=DATA/"pipeline_identity")
    p.add_argument("--nodes",type=Path,default=DATA/"noeuds_modele.json")
    p.add_argument("--dtype",choices=["bf16","fp32","int4"],default="bf16")
    p.add_argument("--training",action="store_true");p.add_argument("--steps",type=int,default=20)
    p.add_argument("--dataset",type=Path,default=Path("corrections_approuvees.json"))
    p.add_argument("--output",type=Path,default=Path("adaptateur_distribue"))
    p.add_argument("--database",type=Path,default=DATA/"atlas.sqlite3")
    p.add_argument("--batch",type=Path);p.add_argument("--adapter",type=Path);p.add_argument("--atlas-data",type=Path,default=DATA);args=p.parse_args()
    from .limits import read as read_limits,probe as limits_probe
    limits=read_limits(args.atlas_data)
    if limits["model_root"] and args.root==DATA/"neuronal":args.root=Path(limits["model_root"])
    base=base_folder(args.root,args.base)
    if args.command=="prepare":
        if args.base=="native":raise ValueError("Atlas-Natif ne se télécharge pas. Lance ENTRAINER_ATLAS_NATIF.bat.")
        from .neural_runtime import download
        if input(f"Télécharger le checkpoint complet {BRAINS[args.base]['repo']} (disque conseillé {BRAINS[args.base]['disk']} Gio) ? [o/N] ").lower()!="o":return
        args.root.mkdir(parents=True,exist_ok=True);download(args.root,args.base);return
    if args.command=="export":
        from .memory import Memory
        from .experience import Experience
        if not args.database.is_file():raise ValueError("Base de données Atlas introuvable.")
        data=Experience(Memory(args.database)).snapshot()
        if args.dataset.exists():raise ValueError("Fichier déjà présent ; choisir un nouveau chemin.")
        secure_write(args.dataset,json.dumps(data,ensure_ascii=False,indent=2).encode())
        print("Corrections utilisateur validées exportées :",args.dataset);return
    offline()
    if args.command=="register":
        import getpass
        path=args.nodes
        rows=json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else []
        node=validate_node({"name":input("Nom du PC : ").strip(),"url":input("URL HTTPS du nœud : ").strip(),
                            "id":input("Identifiant : ").strip(),"fingerprint":input("Empreinte SHA256 : ").strip(),
                            "token":getpass.getpass("Secret du nœud : ").strip()})
        if len(rows)>=32 or any(r["id"]==node["id"] for r in rows):raise ValueError("Nœud déjà inscrit ou limite de 32 atteinte.")
        h=rpc(node,"health")
        print("Checkpoint :",h["manifest"]["arch"],"révision :",h["manifest"]["revision"],"appareil :",h["device"],"mémoire libre Gio :",h["free_gib"])
        if input("Confirmer cette identité vérifiée ? [o/N] ").lower()!="o":return
        rows.append({k:node[k] for k in ("name","url","id","fingerprint","token")})
        secure_write(path,json.dumps(rows,ensure_ascii=False,indent=2).encode());print("Nœud inscrit :",path);return
    if args.command=="node":
        if not private_ip(args.bind):raise ValueError("IPv4 privée/VPN seulement.")
        ident,cert,key=setup(args.identity_dir)
        print(json.dumps({"name":ident["name"],"url":f"https://{args.bind}:{args.port}",**{k:ident[k] for k in ("id","token","fingerprint")}},ensure_ascii=False,indent=2),flush=True)
        print("Vérification complète des poids locaux (lecture disque)...",flush=True)
        import torch
        if limits["cpu_threads"]:torch.set_num_threads(limits["cpu_threads"])
        service=StageService(base,args.device,probe=lambda:limits_probe(args.device,limits,base))
        print("Réseau privé/VPN de confiance uniquement. Laisser cette fenêtre ouverte.",flush=True)
        with StageServer((args.bind,args.port),service,ident,server_context(cert,key)) as server:server.serve_forever()
        return
    if args.command=="auto":
        from .managed import run_managed
        run_managed(args,base);return
    print("Vérification complète des poids locaux (lecture disque)...",flush=True)
    pipe=Pipeline(base,read_nodes(args.nodes),args.dtype,args.training or args.command=="train")
    print(json.dumps(pipe.planning(args.adapter),ensure_ascii=False,indent=2),flush=True)
    if args.command=="plan":return
    if args.command=="train" and (not 1<=args.steps<=500 or args.output.exists()):raise ValueError("1 à 500 étapes ; choisir un nouveau dossier de sortie.")
    if input("Réserver ces machines et charger les couches ? [o/N] ").strip().lower()!="o":return
    with pipe:
        if args.adapter:pipe.restore(args.adapter)
        if args.command=="train":
            if input("Confirmer l'envoi des activations/gradients des corrections aux PC de confiance ? [o/N] ").lower()!="o":return
            train(pipe,json.loads(args.dataset.read_text(encoding="utf-8-sig")),args.output,args.steps)
        elif args.command=="batch":
            if not args.batch:raise ValueError("Fichier --batch JSON obligatoire.")
            print(json.dumps(pipe.generate_many(json.loads(args.batch.read_text(encoding="utf-8-sig"))),ensure_ascii=False,indent=2))
        elif args.command=="serve":
            from .pipeline_bridge import serve
            serve(pipe,args.atlas_data,args.base)
        else:
            print("Chat distribué. /quit pour libérer les machines ; /reset pour effacer l'historique.")
            messages=[]
            while True:
                q=input("\nToi > ").strip()
                if q=="/quit":break
                if q=="/reset":messages=[];continue
                if not q:continue
                try:r=pipe.generate(messages+[{"role":"user","content":q}],96)
                except ValueError as exc:print(exc);continue
                print("Atlas >",r["answer"],f"({r['tokens_per_sec']} tokens/s)")
                messages.extend([{"role":"user","content":q},{"role":"assistant","content":r["answer"]}])
if __name__=="__main__":
    try:main()
    except KeyboardInterrupt:print("\nArrêt.")
    except Exception as exc:print("Atlas distribué :",exc,file=sys.stderr);sys.exit(1)
