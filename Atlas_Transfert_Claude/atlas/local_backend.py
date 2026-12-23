"""Branche interopérable avec un serveur OpenAI-compatible démarré par l'utilisateur en local."""
import http.client
import json
import re
import time
from pathlib import Path
from .worker import secure_write
PREFIX="atlas-ext:"
def config(root):
    try:return json.loads((Path(root)/"local_backend.json").read_text())
    except (OSError,ValueError):return {"port":0}
def configure(root,data):
    p=int(data.get("port",0))
    if p!=0 and not 1024<=p<=65535:raise ValueError("Port local 1024–65535 ou 0 pour désactiver.")
    if p==11435:raise ValueError("Port réservé à Ollama Atlas.")
    ctx=int(data.get("ctx",4096));predict=int(data.get("predict",1024))
    if not 512<=ctx<=262144 or not 1<=predict<=8192:raise ValueError("Contexte/réponse externe invalide.")
    cfg={"port":p,"ctx":ctx,"predict":predict};secure_write(Path(root)/"local_backend.json",json.dumps(cfg).encode());return cfg
def request(root,path,body=None,timeout=2):
    port=int(config(root).get("port",0))
    if not 1024<=port<=65535:raise ValueError("Serveur externe local non configuré.")
    if path not in ("/v1/models","/v1/chat/completions"):raise ValueError("Route inconnue.")
    c=http.client.HTTPConnection("127.0.0.1",port,timeout=timeout)
    try:
        c.request("GET" if body is None else "POST",path,body=json.dumps(body).encode() if body is not None else None,headers={"Content-Type":"application/json"})
        r=c.getresponse();raw=r.read(8*1024**2+1)
        if r.status!=200 or len(raw)>8*1024**2:raise RuntimeError("Réponse locale invalide (HTTP "+str(r.status)+").")
        return json.loads(raw)
    finally:c.close()
def models(root):
    if not config(root).get("port"):return []
    try:
        data=request(root,"/v1/models")["data"]
        return [{"name":PREFIX+r["id"],"size":0,"atlas_external":True} for r in data[:100] if isinstance(r.get("id"),str) and re.fullmatch(r"[a-zA-Z0-9._:/-]{1,250}",r["id"])]
    except (OSError,RuntimeError,ValueError,TypeError,KeyError,http.client.HTTPException):return []
def chat(root,name,messages,predict,json_mode):
    if name not in {m["name"] for m in models(root)}:raise ValueError("Modèle absent du serveur local.")
    body={"model":name[len(PREFIX):],"messages":[dict(m) for m in messages],"stream":False,"max_tokens":min(int(config(root).get("predict",1024)),8192,max(1,int(predict)))}
    if json_mode:body["messages"].insert(0,{"role":"system","content":"Réponds uniquement en JSON valide."})
    start=time.monotonic();r=request(root,"/v1/chat/completions",body,timeout=1800)
    answer=r["choices"][0]["message"]["content"]
    if not isinstance(answer,str) or not answer.strip():raise RuntimeError("Réponse textuelle vide.")
    elapsed=time.monotonic()-start;tokens=r.get("usage",{}).get("completion_tokens")
    return answer,{"model":name,"tokens":tokens,"tokens_per_sec":round(tokens/max(.001,elapsed),2) if isinstance(tokens,int) else None,"total_sec":round(elapsed,3),"timestamp":time.time(),"done_reason":r["choices"][0].get("finish_reason")}
