"""Registre explicite de machines de confiance. Pas de découverte/scan réseau."""
import hashlib
import hmac
import http.client
import json
import re
import ssl
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

from .neural_live import paquets
from .worker import PROMPTS,secure_write

ROLES=("design","review","debug")
MAX_RESPONSE=200000
# v0.10.0 : entraînement délégué (opt-in du nœud). L'adaptateur LoRA encodé en base64 peut peser des dizaines de Mo.
MAX_RESULT=96*1024*1024
PATHS=("/health","/infer","/train/status","/train","/train/cancel","/train/result","/train/cleanup")


def validate_node(data):
    url=str(data.get("url","")).strip().rstrip("/")
    try:p=urlsplit(url);port=p.port
    except ValueError as exc:raise ValueError("URL du nœud invalide.") from exc
    if p.scheme!="https" or not p.hostname or p.username or p.password or p.path or p.query or p.fragment or not port:
        raise ValueError("Utilise https://ADRESSE_DU_PC:9443, sans chemin ni identifiants dans l'URL.")
    if not re.fullmatch(r"[a-zA-Z0-9.:-]+",p.hostname):raise ValueError("Nom d'hôte invalide.")
    port=int(port)
    if not 1<=port<=65535:raise ValueError("Port invalide.")
    fingerprint=str(data.get("fingerprint","")).lower().replace(":","").strip()
    if not re.fullmatch(r"[a-f0-9]{64}",fingerprint):raise ValueError("Empreinte SHA256 (64 caractères) requise.")
    ident=str(data.get("id","")).strip();token=str(data.get("token","")).strip()
    if not re.fullmatch(r"[a-f0-9]{16}",ident) or not re.fullmatch(r"[A-Za-z0-9_-]{32,100}",token):
        raise ValueError("Identifiant ou secret invalide (copie les valeurs du nœud).")
    name=str(data.get("name","")).strip()[:100]
    return {"key":uuid.uuid4().hex,"url":url,"host":p.hostname,"port":port,"fingerprint":fingerprint,"id":ident,
            "token":token,"name":name or p.hostname}


def call(node,path,payload=None,timeout=None):
    if path not in PATHS:raise ValueError("Action réseau inconnue.")
    limit=MAX_RESULT if path=="/train/result" else MAX_RESPONSE
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT);ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    # Certificat auto-signé : pin SHA-256 comparé AVANT d'envoyer le secret.
    # Aucune redirection, aucun proxy global, pas de repli HTTP.
    ctx.check_hostname=False;ctx.verify_mode=ssl.CERT_NONE
    conn=http.client.HTTPSConnection(node["host"],node["port"],context=ctx,timeout=timeout or (5 if path=="/health" else 600))
    try:
        conn.connect()
        peer=conn.sock.getpeercert(binary_form=True)
        if not peer or not hmac.compare_digest(hashlib.sha256(peer).hexdigest(),node["fingerprint"]):
            raise RuntimeError("Certificat du nœud différent de l'empreinte enregistrée. Connexion rejetée.")
        body=json.dumps(payload,ensure_ascii=False).encode() if payload is not None else None
        headers={"X-Atlas-Id":node["id"],"Authorization":"Bearer "+node["token"],"Content-Type":"application/json"}
        peer="dev:pc-"+str(node.get("key",""));start=time.monotonic()
        paquets.emit("PKT","s:reseau",peer,"Demande "+path,body,len(body or b""),state="envoi")
        conn.request("POST" if body is not None else "GET",path,body=body,headers=headers)
        r=conn.getresponse();data=r.read(limit+1)
        paquets.emit("PKT",peer,"s:reseau",f"Réponse à {path}, HTTP {r.status}",data,ms=(time.monotonic()-start)*1000)
        if len(data)>limit:raise RuntimeError("Réponse du nœud trop grande.")
        obj=json.loads(data)
        if not isinstance(obj,dict):raise RuntimeError("Réponse du nœud invalide.")
        if r.status!=200:raise RuntimeError(f"Nœud HTTP {r.status} : {str(obj.get('error',''))[:300]}")
        return obj
    finally:conn.close()


def capacity(health):
    """Force d'une machine d'après ce qu'elle annonce : débit mesuré s'il existe, sinon mémoire de sa carte, puis mémoire vive. 0 : elle ne peut pas aider."""
    if not health.get("online") or not health.get("connected") or health.get("busy") or not health.get("models"):return 0
    speed=float((health.get("metrics") or {}).get("tokens_per_sec") or 0);hw=health.get("hardware") or {}
    vram=max((float(g.get("vram") or 0) for g in [*(hw.get("gpu") or []),*(hw.get("gpu_other") or [])]),default=0)
    return round(1+speed+vram*2+float(hw.get("ram") or 0)/8,1)


class Cluster:
    parc=None      # v0.64.0 : le mini-datacenter, dont les PC reliés d'un clic donnent aussi leur avis
    def __init__(self,path):
        self.path=Path(path)/"nodes.json";self.lock=threading.Lock()
        self.nodes=[]
        if self.path.exists():
            try:self.nodes=json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError,ValueError):self.nodes=[]
    def save(self):
        secure_write(self.path,json.dumps(self.nodes,ensure_ascii=False,indent=2).encode())
    def add(self,data):
        node=validate_node(data)
        # Vérification humaine de l'empreinte + authentification effective avant inscription.
        health=call(node,"/health")
        if health.get("id")!=node["id"]:raise ValueError("Identité du nœud incohérente.")
        with self.lock:
            if len(self.nodes)>=8:raise ValueError("8 nœuds maximum dans cette version.")
            if any(n["id"]==node["id"] for n in self.nodes):raise ValueError("Nœud déjà inscrit.")
            self.nodes.append(node);self.save()
        return health
    def delete(self,key):
        with self.lock:
            self.nodes=[n for n in self.nodes if n["key"]!=key];self.save()
    def enable(self,key,on):
        """Désactivée, une machine reste inscrite mais ne reçoit plus aucune demande."""
        self.get(key)
        with self.lock:
            self.nodes=[{**n,"off":not on} if n["key"]==key else n for n in self.nodes];self.save()
    def list(self):
        with self.lock:
            return [{k:n[k] for k in ("key","name","url","fingerprint","id")}|{"enabled":not n.get("off")} for n in self.nodes]
    def get(self,key):
        with self.lock:
            node=next((dict(n) for n in self.nodes if n["key"]==key),None)
        if not node:raise ValueError("Machine connectée inconnue.")
        return node
    def training_nodes(self):
        """Machines qui acceptent d'entraîner (lancées avec --allow-training) et leur état d'entraînement."""
        def probe(n):
            base={"key":n["key"],"name":n["name"]}
            try:return {**base,"online":True,**call(n,"/train/status",timeout=8)}
            except Exception as exc:return {**base,"online":False,"enabled":False,"error":str(exc)[:200]}
        nodes=[n for n in self._snapshot() if not n.get("off")]
        if not nodes:return []
        with ThreadPoolExecutor(max_workers=8) as pool:return list(pool.map(probe,nodes))
    def _snapshot(self):
        with self.lock:return [dict(n) for n in self.nodes]
    def health(self):
        def probe(n):
            technical={**{k:n[k] for k in ("key","name","url")},"enabled":not n.get("off")}
            try:
                status=call(n,"/health")
                row={**technical,"online":True,"connected":status.get("connected",False),"models":status.get("models",[]),
                        "hardware":status.get("hardware",{}),"metrics":status.get("metrics",{}),"busy":status.get("busy",False)}
                return {**row,"capacity":capacity(row)}
            except Exception as exc:return {**technical,"online":False,"error":str(exc)[:250]}
        nodes=self._snapshot()
        with ThreadPoolExecutor(max_workers=8) as pool:return list(pool.map(probe,nodes))
    def consult(self,question):
        # v0.32.0 : seules les machines disponibles travaillent, et la plus rapide relit (le rôle le plus long).
        state={h["key"]:h.get("capacity",0) for h in self.health()};known=[n for n in self._snapshot() if not n.get("off")]
        nodes=sorted((n for n in known if state.get(n["key"])),key=lambda n:-state[n["key"]])
        linked=self.parc.advisers() if self.parc else []
        roles=("review","design","debug") if len(nodes)+len(linked)>1 else ROLES
        def near(pair):
            i,d=pair;role=roles[i%len(roles)];name=self.parc.name(d)
            try:return {"name":name,"model":self.parc.live[d]["ia_pc"]["nom"],"answer":self.parc.advise(d,"Expert Atlas indépendant. "+PROMPTS[role],question[:18000])[:8000],"metrics":{},"ok":True,"role":role}
            except Exception as exc:return {"name":name,"ok":False,"error":str(exc)[:250],"role":role}
        def ask(pair):
            i,n=pair
            try:
                r=call(n,"/infer",{"role":roles[i%len(roles)],"question":question[:18000]})
                return {"name":n["name"],"model":str(r.get("model",""))[:100],"answer":str(r.get("answer",""))[:8000],
                        "metrics":r.get("metrics",{}),"ok":True,"role":roles[i%len(roles)]}
            except Exception as exc:return {"name":n["name"],"ok":False,"error":str(exc)[:250],"role":roles[i%len(roles)]}
        # Chaque nœud exécute une inférence indépendante ; l'ordinateur maître synthétise.
        absent=[{"name":n["name"],"ok":False,"error":"Machine éteinte, occupée ou sans IA.","role":""} for n in known if not state.get(n["key"])]
        if not nodes and not linked:return absent
        with ThreadPoolExecutor(max_workers=8) as pool:
            ours=pool.map(near,enumerate(linked,len(nodes)))
            return list(pool.map(ask,enumerate(nodes)))+list(ours)+absent
