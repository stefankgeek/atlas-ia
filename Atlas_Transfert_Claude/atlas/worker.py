"""Nœud Atlas : inférence, HTTPS épinglé, identifiant + secret.
Pour réseau privé/VPN de confiance; jamais serveur Ollama exposé directement.
v0.10.0 : avec --allow-training (opt-in), le nœud peut aussi entraîner une LoRA pour le PC maître
(données seulement, aucun code reçu ; voir atlas/train_node.py).
"""
import argparse
import datetime
import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import socket
import ssl
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .ollama import Engine
from .resources import hardware

CREATING=threading.Lock()               # une seule identité par dossier, même demandée par deux parties d'Atlas à la fois
DEFAULT=Path(os.getenv("LOCALAPPDATA",Path.home()/".local/share"))/"Atlas IA Worker"


def secure_write(path,data):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+".tmp")
    tmp.write_bytes(data)
    if os.name!="nt":os.chmod(tmp,0o600)
    os.replace(tmp,path)


def setup(path):
    """Identité et certificat du dossier, créés la première fois."""
    with CREATING:
        return _setup(path)


def _setup(path):
    path=Path(path);path.mkdir(parents=True,exist_ok=True)
    cfg=path/"identite.json";crt=path/"certificate.pem";key=path/"private.key"
    if cfg.exists() and crt.exists() and key.exists():
        data=json.loads(cfg.read_text(encoding="utf-8"))
        return data,crt,key
    try:
        from cryptography import x509
        from cryptography.x509.oid import NameOID
        from cryptography.hazmat.primitives import hashes,serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
    except ImportError as exc:
        raise RuntimeError("Installe le module cryptography avec INSTALLER.bat.") from exc
    private=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"Atlas Worker")])
    now=datetime.datetime.now(datetime.timezone.utc)
    cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(private.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=5))
        .not_valid_after(now+datetime.timedelta(days=365*3)).sign(private,hashes.SHA256()))
    data={"id":secrets.token_hex(8),"name":socket.gethostname()[:100],"token":secrets.token_urlsafe(36),
          "fingerprint":cert.fingerprint(hashes.SHA256()).hex()}
    secure_write(key,private.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
    secure_write(crt,cert.public_bytes(serialization.Encoding.PEM))
    secure_write(cfg,json.dumps(data,ensure_ascii=False,indent=2).encode())
    return data,crt,key


def server_context(crt,key):
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(str(crt),str(key))
    return ctx


class WorkerServer(ThreadingHTTPServer):
    daemon_threads=True
    request_queue_size=8
    allow_reuse_address=True
    def __init__(self,address,engine,identity,tls):
        super().__init__(address,WorkerHandler)
        self.engine=engine;self.identity=identity;self.tls=tls;self.trainer=None
        self.inference=threading.Lock()
        self.slots=threading.BoundedSemaphore(12)
    def get_request(self):
        sock,addr=super().get_request()
        # TLS handshake is bounded to avoid indefinite idle connections.
        sock.settimeout(4)
        try:
            wrapped=self.tls.wrap_socket(sock,server_side=True)
            wrapped.settimeout(20)
            return wrapped,addr
        except Exception:
            sock.close();raise
    def process_request(self,request,address):
        if not self.slots.acquire(False):
            self.shutdown_request(request);return
        try:super().process_request(request,address)
        except Exception:self.slots.release();raise
    def process_request_thread(self,request,address):
        try:super().process_request_thread(request,address)
        finally:self.slots.release()
    def handle_error(self,request,address):
        # Un client qui refuse l'empreinte déconnecte avant l'envoi des identifiants.
        import sys
        if isinstance(sys.exc_info()[1],(ConnectionError,ssl.SSLError,TimeoutError)):return
        super().handle_error(request,address)


class WorkerHandler(BaseHTTPRequestHandler):
    server_version="AtlasWorker/0.2"
    def log_message(self,*args):pass
    def send_json(self,status,data):
        body=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status);self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store")
        self.end_headers()
        try:self.wfile.write(body)
        except OSError:pass
    def auth(self):
        identity=self.server.identity
        return hmac.compare_digest(self.headers.get("X-Atlas-Id",""),identity["id"]) and hmac.compare_digest(
            self.headers.get("Authorization",""),"Bearer "+identity["token"])
    def do_GET(self):
        if not self.auth():self.send_json(401,{"error":"Non autorisé"});return
        trainer=self.server.trainer
        if self.path=="/train/status":
            if not trainer:self.send_json(403,{"error":"Entraînement non autorisé sur ce nœud (--allow-training)."});return
            try:self.send_json(200,trainer.status())
            except Exception as exc:self.send_json(500,{"error":str(exc)[:300]})
            return
        if self.path!="/health":self.send_json(404,{"error":"Inconnu"});return
        status=self.server.engine.status()
        self.send_json(200,{"name":self.server.identity["name"],"id":self.server.identity["id"],
            "connected":status["connected"],"models":status["models"],"hardware":status["hardware"],
            "busy":self.server.inference.locked() or bool(trainer and trainer.busy()),"metrics":status.get("metrics",{}),
            "training":bool(trainer)})
    def train_post(self):
        trainer=self.server.trainer
        if not trainer:self.send_json(403,{"error":"Entraînement non autorisé sur ce nœud (--allow-training)."});return
        try:
            from .train_node import MAX_BODY
            n=int(self.headers.get("Content-Length",0))
            if not 0<n<=MAX_BODY or self.headers.get("Content-Type")!="application/json":raise ValueError("Format/taille invalide.")
            data=json.loads(self.rfile.read(n))
            action={"/train":trainer.start,"/train/cancel":lambda d:trainer.cancel(),"/train/result":trainer.result,"/train/cleanup":trainer.cleanup}[self.path]
            self.send_json(200,action(data))
        except (ValueError,RuntimeError,OSError,KeyError,TypeError) as exc:self.send_json(400,{"error":str(exc)[:800]})
        except Exception:self.send_json(500,{"error":"Erreur du nœud."})
    def do_POST(self):
        if not self.auth():self.send_json(401,{"error":"Non autorisé"});return
        if self.path in ("/train","/train/cancel","/train/result","/train/cleanup"):self.train_post();return
        if self.path!="/infer":self.send_json(404,{"error":"Inconnu"});return
        if self.server.trainer and self.server.trainer.busy():self.send_json(429,{"error":"Nœud en cours d'entraînement"});return
        if not self.server.inference.acquire(False):self.send_json(429,{"error":"Nœud occupé"});return
        try:
            n=int(self.headers.get("Content-Length",0))
            if not 0<n<=100000 or self.headers.get("Content-Type")!="application/json":
                raise ValueError("Format/taille invalide.")
            data=json.loads(self.rfile.read(n))
            if not isinstance(data,dict):raise ValueError("Objet attendu.")
            question=data.get("question","");role=data.get("role","review")
            if not isinstance(question,str) or not 1<=len(question)<=18000 or role not in ("review","design","debug"):
                raise ValueError("Demande invalide.")
            engine=self.server.engine
            model,ctx,pred,profile=engine.resolve("auto")
            prompts={"review":"Vérifie les erreurs, les hypothèses, les cas limites. Donne un avis concis.",
                     "design":"Propose une solution indépendante et précise, sans exécuter de code.",
                     "debug":"Diagnostique les erreurs du projet et suggère des corrections et tests."}
            response=engine.chat(model,[{"role":"system","content":"Expert Atlas indépendant. "+prompts[role]},
                                      {"role":"user","content":question}],num_ctx=min(ctx,8192),num_predict=min(pred,900))
            self.send_json(200,{"answer":response[:8000],"model":model,"metrics":getattr(engine,"last_metrics",{})})
        except (ValueError,RuntimeError,OSError) as exc:self.send_json(400,{"error":str(exc)[:800]})
        except Exception:self.send_json(500,{"error":"Erreur du nœud."})
        finally:self.server.inference.release()


def neural_root(data_dir):
    """Checkpoints préparés : ceux de l'installation Atlas de ce PC s'ils existent, sinon le dossier du nœud."""
    local=Path(os.getenv("LOCALAPPDATA",Path.home()/".local/share"))/"Atlas IA Local"/"neuronal"
    return local if local.is_dir() else Path(data_dir)/"neuronal"


def main():
    parser=argparse.ArgumentParser(description="Atlas Worker — réseau privé/VPN")
    parser.add_argument("--bind",default="127.0.0.1")
    parser.add_argument("--port",type=int,default=9443)
    parser.add_argument("--data-dir",type=Path,default=DEFAULT)
    parser.add_argument("--identity-only",action="store_true")
    parser.add_argument("--interactive",action="store_true")
    parser.add_argument("--allow-training",action="store_true",help="Autorise le PC maître à entraîner une LoRA ici (v0.10.0).")
    parser.add_argument("--neural-root",type=Path,default=None,help="Dossier des checkpoints préparés (défaut : celui d'Atlas sur ce PC).")
    args=parser.parse_args()
    if args.interactive and not args.identity_only:
        print("Choisis l'adresse IPv4 privée/VPN de CE PC (ipconfig), pas l'adresse du maître.")
        print("127.0.0.1 : essai local uniquement. Exemples privés : 192.168.1.50, 10.1.0.10, 100.x.x.x (VPN).")
        args.bind=input("Adresse d'écoute [127.0.0.1] : ").strip() or "127.0.0.1"
    try:
        addr=ipaddress.IPv4Address(args.bind)
        private=any(addr in ipaddress.IPv4Network(x) for x in ("127.0.0.0/8","10.0.0.0/8","172.16.0.0/12","192.168.0.0/16","100.64.0.0/10"))
        if not private:raise ValueError()
    except ValueError:
        parser.error("Adresse IPv4 privée, loopback ou VPN CGNAT obligatoire ; aucune écoute publique.")
    ident,crt,key=setup(args.data_dir)
    print("\nIdentité du nœud (partage uniquement avec ton ordinateur maître) :")
    print("Nom :",ident["name"],"\nIdentifiant :",ident["id"],"\nSecret :",ident["token"],"\nEmpreinte SHA256 :",ident["fingerprint"],flush=True)
    if args.identity_only:return
    engine=Engine(args.data_dir)
    server=WorkerServer((args.bind,args.port),engine,ident,server_context(crt,key))
    if args.interactive and not args.allow_training:
        args.allow_training=input("Autoriser le PC maître à entraîner Atlas sur ce PC avec sa mémoire ? [o/N] ").strip().lower()=="o"
    if args.allow_training:
        from .train_node import TrainingNode
        root=args.neural_root or neural_root(args.data_dir)
        server.trainer=TrainingNode(root)
        print("Entraînement autorisé : checkpoints lus dans",root,flush=True)
    print(f"\nNœud HTTPS : https://{args.bind}:{server.server_port} — laisser cette fenêtre ouverte.",flush=True)
    print("Utilise un réseau privé de confiance ou un VPN. Ne publie pas le port Ollama 11435.",flush=True)
    threading.Thread(target=engine.start,daemon=True).start()
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close();engine.close()


if __name__=="__main__":main()
