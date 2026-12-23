"""Lancement Atlas + llama.cpp sur Android/Termux ou Linux, sans moteur distant."""
import argparse
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from .gguf import command,ready
from .local_backend import configure,config
from .resources import memory_info
from .worker import secure_write

def profile(ram_free,cores,model_gib):
    # Modèles quantifiés petits, contextes courts, marge OS.
    if ram_free and model_gib+0.65>ram_free*0.78:
        raise ValueError("RAM disponible estimée insuffisante. Essaie un GGUF 0.6B plus léger.")
    return {"threads":max(1,min(4,int(cores)//2 or 1)), "ctx":1024 if ram_free<3 else 2048}

def stop(p):
    if p and p.poll() is None:
        p.terminate()
        try:p.wait(timeout=8)
        except subprocess.TimeoutExpired:p.kill();p.wait(timeout=5)

def main():
    p=argparse.ArgumentParser(description="Atlas mobile local — profil éco CPU")
    p.add_argument("--model",type=Path,required=True)
    p.add_argument("--binary",type=Path)
    p.add_argument("--data-dir",type=Path,default=Path.home()/".atlas-mobile")
    p.add_argument("--port",type=int,default=8765)
    p.add_argument("--engine-port",type=int,default=8091)
    args=p.parse_args()
    binary=args.binary or shutil.which("llama-server")
    if not binary:raise SystemExit("llama-server absent : consulte GUIDE_ANDROID.md.")
    if not 1024<=args.port<=65535 or args.port==args.engine_port:raise ValueError("Port interface invalide.")
    for port in (args.port,args.engine_port):
        with socket.socket() as test:test.bind(("127.0.0.1",port))
    if not args.model.is_file():raise ValueError("Fichier GGUF introuvable.")
    _,free=memory_info();prof=profile(free,os.cpu_count() or 1,args.model.stat().st_size/1024**3)
    cmd=command(binary,args.model,args.engine_port,prof["ctx"],0,"none","")+["-t",str(prof["threads"]),"--alias","atlas-mobile","--parallel","1"]
    print(f"Profil éco : {prof['threads']} thread(s), contexte {prof['ctx']}, RAM libre {free} Gio. CPU seulement.")
    if input("Confirmer le lancement du modèle local ? [o/N] ").strip().lower()!="o":return
    args.data_dir.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",PYTHONUTF8="1",ATLAS_MOBILE="1")
    previous=config(args.data_dir);engine=ui=None
    try:
        engine=subprocess.Popen(cmd,env=env)
        deadline=time.monotonic()+300
        while engine.poll() is None and not ready(args.engine_port):
            if time.monotonic()>deadline:raise RuntimeError("Chargement trop long / mémoire insuffisante.")
            time.sleep(2)
        if engine.poll() is not None:raise RuntimeError("llama-server s'est arrêté.")
        configure(args.data_dir,{"port":args.engine_port,"ctx":prof["ctx"],"predict":256})
        ui=subprocess.Popen([sys.executable,"-m","atlas.server","--data-dir",str(args.data_dir),"--port",str(args.port),"--no-browser","--no-ollama"],env=env)
        url=f"http://127.0.0.1:{args.port}/"
        print("Ouvre dans ton navigateur :",url,"\nCtrl+C arrête les deux processus.",flush=True)
        opener=shutil.which("termux-open-url")
        if opener:
            time.sleep(2)
            subprocess.run([opener,url],check=False)
        while engine.poll() is None and ui.poll() is None:time.sleep(2)
    finally:
        stop(ui);stop(engine);configure(args.data_dir,previous)
if __name__=="__main__":
    try:main()
    except KeyboardInterrupt:pass
    except Exception as exc:raise SystemExit("Atlas Mobile : "+str(exc))
