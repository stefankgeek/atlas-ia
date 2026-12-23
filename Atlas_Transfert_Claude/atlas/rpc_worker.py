"""Nœud CPU GGML expérimental : RPC loopback et tunnel SSH inverse.
Le canal SSH authentifie le coordinateur, mais n'élimine PAS les failles de
l'implémentation RPC. À réserver à des appareils de confiance et tests isolés.
"""
import argparse
import os
import re
import shutil
import socket
import subprocess
import time
from pathlib import Path
from .pipeline import private_ip
from .resources import memory_info
from .mobile import stop

def commands(binary,ssh,host,user,ssh_port,remote_port,local_port,threads,device="CPU"):
    b=Path(binary).resolve();s=Path(ssh).resolve()
    if not b.is_file() or b.name.lower() not in ("ggml-rpc-server","ggml-rpc-server.exe","rpc-server","rpc-server.exe"):raise ValueError("Binaire RPC officiel requis.")
    if not s.is_file() or s.name.lower() not in ("ssh","ssh.exe"):raise ValueError("OpenSSH local requis.")
    if not private_ip(host) or host.startswith("127."):raise ValueError("IPv4 privée/VPN du coordinateur requise.")
    if not re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}",user) or user.startswith("-"):raise ValueError("Identifiant SSH invalide.")
    if not 1024<=local_port<=65535 or not 1024<=remote_port<=65535 or remote_port in (11435,8765) or not 1<=ssh_port<=65535:raise ValueError("Ports invalides.")
    if not 1<=threads<=(os.cpu_count() or 1):raise ValueError("Nombre de threads invalide.")
    if not re.fullmatch(r"(CPU|CUDA[0-9]{1,2}|Vulkan[0-9]{1,2})",device):raise ValueError("Choisis un périphérique explicitement pris en charge.")
    rpc=[str(b),"--host","127.0.0.1","--port",str(local_port),"--threads",str(threads),"--device",device]
    # -F none neutralise une config utilisateur potentiellement incompatible.
    tunnel=[str(s),"-F","none","-N","-T","-o","StrictHostKeyChecking=yes","-o","BatchMode=yes","-o","ExitOnForwardFailure=yes",
            "-o","ServerAliveInterval=20","-o","ServerAliveCountMax=3","-p",str(ssh_port),
            "-R",f"127.0.0.1:{remote_port}:127.0.0.1:{local_port}",user+"@"+host]
    return rpc,tunnel

def main():
    p=argparse.ArgumentParser(description="Atlas : contribution CPU/RAM via GGML RPC + SSH (prototype)")
    p.add_argument("--host");p.add_argument("--user");p.add_argument("--remote-port",type=int)
    p.add_argument("--local-port",type=int,default=50052);p.add_argument("--ssh-port",type=int,default=22)
    p.add_argument("--threads",type=int,default=max(1,min(4,(os.cpu_count() or 1)//2 or 1)))
    p.add_argument("--device",default="CPU");p.add_argument("--binary",type=Path);args=p.parse_args()
    binary=args.binary or shutil.which("ggml-rpc-server") or shutil.which("rpc-server");ssh=shutil.which("ssh")
    if not binary or not ssh:raise RuntimeError("Installe le binaire GGML RPC officiel compatible et OpenSSH. Voir GUIDE_CERVEAU_PARTAGE.md.")
    host=args.host or input("IPv4 privée/VPN du coordinateur : ").strip()
    user=args.user or input("Compte SSH de confiance : ").strip()
    port=args.remote_port or int(input("Port unique du tunnel sur le coordinateur (51001, 51002...) : "))
    rpc,tunnel=commands(binary,ssh,host,user,args.ssh_port,port,args.local_port,args.threads,args.device)
    total,free=memory_info()
    print(f"RAM détectée {total} Gio, libre {free} Gio ; {args.threads} threads. Pas de quota matériel garanti.")
    print("RPC fragile, non sécurisé en lui-même. Tests isolés, données non sensibles, appareil de confiance. SSH : clé et empreinte déjà vérifiées, GatewayPorts=no sur le coordinateur.")
    if input("Autoriser ce nœud de calcul (o/N) ? ").strip().lower()!="o":return
    with socket.socket() as test:test.bind(("127.0.0.1",args.local_port))
    r=t=None
    try:
        # Des signaux répétitifs de surveillance ne doivent pas bombarder le RPC brut :
        # lancer le tunnel après une courte fenêtre de démarrage, pas de trafic de probe.
        r=subprocess.Popen(rpc);time.sleep(2)
        if r.poll() is not None:raise RuntimeError("RPC indisponible : vérifie la version/compilation et le périphérique.")
        t=subprocess.Popen(tunnel);time.sleep(2)
        if t.poll() is not None:raise RuntimeError("Tunnel non établi. Vérifie la clé SSH, l'empreinte et le port unique.")
        print(f"Dans Atlas coordinateur, ajoute 127.0.0.1:{port} à la liste RPC. Laisse ce terminal ouvert. Ctrl+C pour couper.",flush=True)
        while r.poll() is None and t.poll() is None:time.sleep(2)
        raise RuntimeError("Nœud ou tunnel arrêté : recharge le modèle sur les nœuds restants.")
    finally:stop(t);stop(r)
if __name__=="__main__":
    try:main()
    except KeyboardInterrupt:pass
    except Exception as exc:raise SystemExit("Atlas Worker GGML : "+str(exc))
