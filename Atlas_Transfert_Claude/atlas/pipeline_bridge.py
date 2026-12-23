"""Pont HTTPS réseau -> HTTP loopback local, authentifié par un secret de session."""
import hmac
import http.client
import json
import secrets
import threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from .worker import secure_write

PREFIX="atlas-shared:"
def bridge_request(root,action,payload=None,timeout=1):
    path=Path(root)/"pipeline_bridge.json"
    if not path.is_file():return None
    data=json.loads(path.read_text(encoding="utf-8"))
    port=int(data["port"]);token=data["token"]
    if not 1024<=port<=65535 or not isinstance(token,str) or len(token)<32:raise ValueError("Pont local invalide.")
    conn=http.client.HTTPConnection("127.0.0.1",port,timeout=timeout)
    try:
        conn.request("POST","/"+action,body=json.dumps(payload or {},ensure_ascii=False).encode(),headers={"Content-Type":"application/json","Authorization":"Bearer "+token})
        r=conn.getresponse();raw=r.read(2*1024**2+1)
        if len(raw)>2*1024**2:raise RuntimeError("Réponse locale trop grande.")
        obj=json.loads(raw)
        if r.status!=200:raise RuntimeError(obj.get("error","Pont indisponible"))
        return obj
    finally:conn.close()

def bridge_alive(root):
    try:return bool(bridge_request(root,"ping"))
    except (OSError,ValueError,RuntimeError,KeyError,http.client.HTTPException):return False

def bridge_status(root):
    try:return bridge_request(root,"health")
    except (OSError,ValueError,RuntimeError,KeyError,http.client.HTTPException):return None

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def respond(self,status,obj):
        body=json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(status);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store");self.end_headers()
        try:self.wfile.write(body)
        except OSError:pass
    def do_POST(self):
        srv=self.server
        if self.headers.get("Host")!=f"127.0.0.1:{srv.server_port}" or not hmac.compare_digest(self.headers.get("Authorization",""),"Bearer "+srv.token):
            self.respond(403,{"error":"Non autorisé."});return
        try:n=int(self.headers.get("Content-Length",0))
        except ValueError:n=0
        if self.path in ("/ping","/health") and 0<n<=1000:
            # Lire la requête en entier avant de répondre : sinon Windows peut couper la connexion et perdre la réponse,
            # et le modèle partagé disparaît un instant de la liste.
            self.connection.settimeout(10)
            try:self.rfile.read(n)
            except OSError:return
        if self.path=="/ping":self.respond(200,{"alive":True});return
        if self.path=="/health":
            if srv.failed:self.respond(503,{"error":"Session interrompue."});return
            if hasattr(srv.pipe,"status"):
                status=srv.pipe.status()
                if not status["ready"]:self.respond(503,{"error":status["message"]});return
            self.respond(200,{"name":srv.name,"busy":srv.lock.locked(),"stages":len(srv.pipe.shards)});return
        if self.path not in ("/chat","/batch"):self.respond(404,{"error":"Action inconnue."});return
        if not srv.lock.acquire(False):self.respond(409,{"error":"Modèle partagé occupé."});return
        try:
            n=int(self.headers.get("Content-Length",0))
            if not 0<n<=100000:raise ValueError("Requête trop grande.")
            self.connection.settimeout(10)
            obj=json.loads(self.rfile.read(n))
            if self.path=="/batch":
                self.respond(200,srv.pipe.generate_many(obj["requests"],obj.get("workers",3)));return
            messages=obj["messages"]
            if not isinstance(messages,list) or not 1<=len(messages)<=30 or any(m.get("role") not in ("system","user","assistant") or not isinstance(m.get("content"),str) for m in messages):raise ValueError("Messages invalides.")
            if srv.failed:raise ValueError("Session interrompue ; redémarrer le pont et les nœuds.")
            self.respond(200,srv.pipe.generate(messages,obj.get("predict",128),obj.get("json_mode",False) is True))
        except ValueError as exc:self.respond(400,{"error":str(exc)[:800]})
        except Exception as exc:
            if not hasattr(srv.pipe,"status"):srv.failed=True
            self.respond(500,{"error":"Session distribuée interrompue : "+str(exc)[:600]})
        finally:srv.lock.release()

def serve(pipe,root,key):
    root=Path(root);path=root/"pipeline_bridge.json"
    if bridge_alive(root):raise ValueError("Un pont de modèle partagé est déjà actif.")
    with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        server.daemon_threads=False;server.token=secrets.token_urlsafe(36);server.pipe=pipe;server.name=PREFIX+key;server.lock=threading.Lock();server.failed=False
        secure_write(path,json.dumps({"port":server.server_port,"token":server.token}).encode())
        print(f"Pont {server.name} démarré ; le modèle apparaît dès que le cluster est prêt. Ctrl+C pour arrêter.",flush=True)
        try:server.serve_forever()
        finally:
            # Ne pas supprimer le fichier d'une autre instance.
            try:
                if json.loads(path.read_text())["token"]==server.token:path.unlink()
            except (OSError,ValueError,KeyError):pass
