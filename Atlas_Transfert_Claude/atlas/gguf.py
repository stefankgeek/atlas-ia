"""Lanceur optionnel d'un llama-server local multi-GPU et d'un GGUF déjà présent."""
import argparse
import http.client
import json
import math
import os
import re
import socket
import subprocess
import time
from pathlib import Path
from .pipeline import DATA
from .local_backend import configure,config

def rpc_endpoints(value):
    if not value:return []
    entries=value.split(",")
    if len(entries)>32 or len(set(entries))!=len(entries):raise ValueError("32 tunnels RPC uniques maximum.")
    for e in entries:
        if not re.fullmatch(r"127\.0\.0\.1:[0-9]{1,5}",e) or not 1024<=int(e.rsplit(":",1)[1])<=65535:raise ValueError("RPC uniquement via des tunnels loopback authentifiés.")
    return entries

def command(binary,model,port,ctx,layers,split,ratios,rpc=""):
    binary=Path(binary).resolve();model=Path(model).resolve()
    if not binary.is_file() or binary.name.lower() not in ("llama-server","llama-server.exe"):
        raise ValueError("Choisis un exécutable llama-server officiel installé localement.")
    if not model.is_file() or model.suffix.lower()!=".gguf":raise ValueError("Un modèle GGUF local est requis.")
    with model.open("rb") as f:
        if f.read(4)!=b"GGUF":raise ValueError("En-tête GGUF incorrect.")
    if not 1024<=port<=65535 or port==11435 or not 512<=ctx<=262144 or not 0<=layers<=999:raise ValueError("Port, contexte ou GPU layers invalides.")
    if split not in ("none","layer","row","tensor"):raise ValueError("Mode de partage invalide.")
    args=[str(binary),"-m",str(model),"--host","127.0.0.1","--port",str(port),"-c",str(ctx),"-ngl",str(layers),"--split-mode",split]
    if ratios:
        values=[float(v) for v in ratios.split(",")]
        if not values or len(values)>16 or any(not math.isfinite(v) or v<0 for v in values) or not any(values):raise ValueError("Proportions GPU invalides.")
        args+=["--tensor-split",",".join(str(x) for x in values)]
    endpoints=rpc_endpoints(rpc)
    if endpoints:
        if split!="layer":raise ValueError("Le mode RPC impose le partage par couches.")
        if any(int(e.split(":")[1]) in (port,11435) for e in endpoints):raise ValueError("Port RPC réservé ou en conflit.")
        args+=["--rpc",",".join(endpoints)]
    return args

def ready(port):
    c=http.client.HTTPConnection("127.0.0.1",port,timeout=2)
    try:
        c.request("GET","/v1/models");r=c.getresponse()
        return r.status==200 and bool(json.loads(r.read(1024**2))["data"])
    except (OSError,ValueError,KeyError,http.client.HTTPException):return False
    finally:c.close()
def run(args):
    cmd=command(args.binary,args.model,args.port,args.ctx,args.layers,args.split,args.ratios,args.rpc)
    if args.cuda_gpus:
        ids=[int(x) for x in args.cuda_gpus.split(",")]
        if len(set(ids))!=len(ids) or any(x<0 or x>63 for x in ids):raise ValueError("Indices CUDA invalides.")
    else:ids=None
    with socket.socket() as test:
        test.bind(("127.0.0.1",args.port))
    if args.rpc:
        print("RPC EXPÉRIMENTAL, non authentifié en lui-même : tunnels SSH privés uniquement, appareils de confiance isolés, aucune donnée sensible. Les nœuds doivent rester connectés.",flush=True)
        if input("Confirmer cette expérimentation avec des appareils approuvés ? [o/N] ").strip().lower()!="o":return
    print("Moteur local :",cmd[0],"\nGGUF :",cmd[2],"\nPartage :",args.split,flush=True)
    if input("Confirmer le lancement de cet exécutable de confiance ? [o/N] ").strip().lower()!="o":return
    env=dict(os.environ,HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
    if ids is not None:env["CUDA_DEVICE_ORDER"]="PCI_BUS_ID";env["CUDA_VISIBLE_DEVICES"]=",".join(str(i) for i in ids)
    previous=config(args.data_dir)
    proc=subprocess.Popen(cmd,env=env)
    linked=False
    try:
        deadline=time.monotonic()+1800
        while proc.poll() is None and time.monotonic()<deadline:
            if ready(args.port):
                if proc.poll() is not None:break
                configure(args.data_dir,{"port":args.port,"ctx":args.ctx});linked=True
                print("Moteur GGUF prêt dans Atlas : modèle atlas-ext:... ; Ctrl+C pour arrêter.",flush=True)
                while proc.poll() is None:time.sleep(2)
                return
            time.sleep(2)
        raise RuntimeError("llama-server n'est pas prêt. Consulte sa console et la compatibilité des arguments.")
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:proc.wait(10)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
        if linked and config(args.data_dir).get("port")==args.port:configure(args.data_dir,previous)
def main():
    p=argparse.ArgumentParser(description="Atlas — lancer un GGUF local, sans téléchargement ni RPC public.")
    p.add_argument("--binary",type=Path);p.add_argument("--model",type=Path)
    p.add_argument("--port",type=int,default=8091);p.add_argument("--ctx",type=int,default=8192)
    p.add_argument("--layers",type=int,default=999);p.add_argument("--split",choices=["none","layer","row","tensor"],default="layer")
    p.add_argument("--ratios",default="");p.add_argument("--cuda-gpus",default="")
    p.add_argument("--rpc",default="",help="Endpoints loopback de tunnels SSH, p. ex. 127.0.0.1:51001,127.0.0.1:51002")
    p.add_argument("--ask-rpc",action="store_true")
    p.add_argument("--data-dir",type=Path,default=DATA);args=p.parse_args()
    if not args.binary:args.binary=Path(input("Chemin de llama-server local : ").strip().strip('"'))
    if not args.model:args.model=Path(input("Chemin du fichier GGUF local : ").strip().strip('"'))
    if args.ask_rpc:args.rpc=input("Endpoints des tunnels 127.0.0.1:PORT séparés par des virgules : ").strip()
    run(args)
if __name__=="__main__":
    try:main()
    except KeyboardInterrupt:pass
    except Exception as exc:raise SystemExit("Atlas GGUF : "+str(exc))
