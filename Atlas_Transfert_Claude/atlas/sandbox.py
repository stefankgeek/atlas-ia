"""Lancement de tests dans un conteneur Linux local avec restrictions.
Aucun fallback vers l'hôte. Les commandes et images viennent de presets, pas du LLM.
"""
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path

RUNTIMES={
    "python":{"label":"Python 3.12","image":"python:3.12-slim","source":"solution.py","test":"test_solution.py",
              "command":["python","-I","-B","-m","unittest","discover","-s","/workspace","-p","test_solution.py","-v"],
              "contract":"solution.py exporte les fonctions/classes testées par test_solution.py. Tests unittest.TestCase, au moins trois cas. Bibliothèque standard uniquement."},
    "javascript":{"label":"JavaScript / Node 22","image":"node:22-bookworm-slim","source":"solution.js","test":"test_solution.js",
              "command":["node","--test","test_solution.js"],
              "contract":"CommonJS, solution.js exporte les fonctions avec module.exports ; test_solution.js utilise node:test et node:assert/strict, au moins trois cas."},
    "c":{"label":"C (C17)","image":"gcc:14","source":"solution.c","test":"test_solution.c",
              "command":["sh","-c","cc -std=c17 -Wall -Wextra solution.c test_solution.c -o /tmp/atlas-test -lm && /tmp/atlas-test"],
              "contract":"solution.c contient les fonctions, sans main. test_solution.c contient les prototypes et main, plusieurs assert, retourne un code non nul si échec."},
    "cpp":{"label":"C++ (C++20)","image":"gcc:14","source":"solution.cpp","test":"test_solution.cpp",
              "command":["sh","-c","c++ -std=c++20 -Wall -Wextra solution.cpp test_solution.cpp -o /tmp/atlas-test && /tmp/atlas-test"],
              "contract":"solution.cpp contient les fonctions sans main, test_solution.cpp prototypes et main avec au moins trois assert."},
    "rust":{"label":"Rust","image":"rust:1.85-slim-bookworm","source":"solution.rs","test":"test_solution.rs",
              "command":["sh","-c","rustc --edition=2021 --test test_solution.rs -o /tmp/atlas-test && /tmp/atlas-test"],
              "contract":"solution.rs expose des fonctions pub. test_solution.rs contient #[path=\"solution.rs\"] mod solution; au moins 3 fonctions #[test], sans crates externes."},
    "go":{"label":"Go","image":"golang:1.24-bookworm","source":"solution.go","test":"solution_test.go",
              "command":["go","test","-v","solution.go","solution_test.go"],
              "contract":"package solution dans les deux fichiers, fonctions testées via testing.T, au moins trois cas. Bibliothèque standard uniquement."},
    "java":{"label":"Java 21","image":"eclipse-temurin:21-jdk","source":"Solution.java","test":"TestSolution.java",
              "command":["sh","-c","javac -d /tmp/classes Solution.java TestSolution.java && java -ea -cp /tmp/classes TestSolution"],
              "contract":"class Solution et class TestSolution sans package. TestSolution.main exécute au moins trois assert ou vérifications lançant AssertionError. Bibliothèque standard uniquement."},
    "ruby":{"label":"Ruby 3.3","image":"ruby:3.3-slim","source":"solution.rb","test":"test_solution.rb",
            "command":["ruby","test_solution.rb"],"contract":"solution.rb fonctions/classes ; test_solution.rb utilise require_relative 'solution', vérifie au moins trois cas et raise en échec. Bibliothèque standard."},
    "php":{"label":"PHP 8.3","image":"php:8.3-cli","source":"solution.php","test":"test_solution.php",
           "command":["php","-d","display_errors=1","test_solution.php"],"contract":"solution.php fonctions/classes ; test_solution.php require __DIR__.'/solution.php'; teste au moins trois cas, throw RuntimeException en échec. Bibliothèque standard."},
    "typescript":{"label":"TypeScript / Node 22","image":"node:22-bookworm-slim","source":"solution.ts","test":"test_solution.ts",
              "command":["node","--experimental-strip-types","--disable-warning=ExperimentalWarning","--test","test_solution.ts"],
              "contract":"TypeScript sans enum ni namespace (types effaçables). solution.ts exporte avec export ; test_solution.ts importe depuis './solution.ts' et utilise node:test et node:assert/strict, au moins trois cas."},
    "haskell":{"label":"Haskell (GHC 9.10)","image":"haskell:9.10","source":"Solution.hs","test":"test_solution.hs","tmp_mb":512,"memory_min":1024,
               "command":["sh","-c","ghc -outputdir /tmp/o -i/workspace -o /tmp/atlas-test /workspace/test_solution.hs && /tmp/atlas-test"],
               "contract":"Solution.hs commence par module Solution where ; test_solution.hs fait import Solution et import System.Exit, puis main vérifie au moins trois cas et appelle exitFailure en cas d'échec. Paquets de base uniquement."},
    "dart":{"label":"Dart","image":"dart:stable","source":"solution.dart","test":"test_solution.dart","tmp_mb":384,
            "command":["dart","--enable-asserts","test_solution.dart"],
            "contract":"solution.dart contient les fonctions ; test_solution.dart fait import 'solution.dart'; et un main() avec au moins trois assert. Sans package externe."},
    "swift":{"label":"Swift 6","image":"swift:6.0","source":"solution.swift","test":"main.swift","tmp_mb":512,"memory_min":1024,
             "command":["sh","-c","swiftc /workspace/solution.swift /workspace/main.swift -module-cache-path /tmp/mc -o /tmp/atlas-test && /tmp/atlas-test"],
             "contract":"solution.swift contient les fonctions (sans code de haut niveau). main.swift contient les vérifications avec precondition ou exit(1) en échec, au moins trois cas. Foundation uniquement."},
    "bash":{"label":"Bash 5","image":"bash:5.2","source":"solution.sh","test":"test_solution.sh",
            "command":["bash","test_solution.sh"],
            "contract":"solution.sh définit des fonctions sans rien exécuter ; test_solution.sh fait source ./solution.sh, vérifie au moins trois cas et termine par exit 1 en cas d'échec."},
    "perl":{"label":"Perl 5.40","image":"perl:5.40-slim","source":"solution.pl","test":"test_solution.pl",
            "command":["perl","test_solution.pl"],
            "contract":"solution.pl définit des sub et se termine par 1; ; test_solution.pl fait require './solution.pl'; use Test::More; au moins trois tests puis done_testing();"},
    "julia":{"label":"Julia 1.11","image":"julia:1.11","source":"solution.jl","test":"test_solution.jl","tmp_mb":512,
             "command":["julia","--startup-file=no","test_solution.jl"],"env":{"JULIA_DEPOT_PATH":"/tmp/julia:"},
             "contract":"solution.jl définit les fonctions ; test_solution.jl fait include(\"solution.jl\"); using Test; @testset avec au moins trois @test. Bibliothèque standard."},
    "elixir":{"label":"Elixir 1.17","image":"elixir:1.17","source":"solution.ex","test":"test_solution.exs",
              "command":["elixir","test_solution.exs"],
              "contract":"solution.ex définit defmodule Solution ; test_solution.exs fait Code.require_file(\"solution.ex\", __DIR__), ExUnit.start(), puis un module de test use ExUnit.Case avec au moins trois tests."},
    "r":{"label":"R 4.4","image":"r-base:4.4.2","source":"solution.R","test":"test_solution.R",
         "command":["Rscript","test_solution.R"],
         "contract":"solution.R définit les fonctions ; test_solution.R fait source(\"solution.R\") puis au moins trois stopifnot(...). Paquets de base uniquement."},
}
MAX_LOG=32000

# Bibliothèques à la demande : installation dans un conteneur séparé, avec réseau, puis tests sans réseau.
# pip n'accepte que des paquets binaires (wheels : aucun setup.py exécuté) ; npm n'exécute aucun script.
DEPS={
    "python":{"file":"requirements.txt","env":{"PYTHONPATH":"/deps"},
              "install":["pip","install","--disable-pip-version-check","--no-input","--only-binary=:all:","--target","/deps","-r","/workspace/requirements.txt"],
              "cache_env":{"PIP_CACHE_DIR":"/cache/pip"}},
    "javascript":{"file":"package.json","env":{"NODE_PATH":"/deps/node_modules"},
                  "install":["sh","-c","cp /workspace/package.json /deps/package.json && cd /deps && npm install --ignore-scripts --no-audit --no-fund --omit=optional --loglevel=error"],
                  "cache_env":{"npm_config_cache":"/cache/npm"}},
}


class SandboxError(RuntimeError):pass


def docker_exe():
    x=shutil.which("docker")
    if x:return x
    if os.name=="nt":
        candidate=Path(os.getenv("ProgramFiles","C:/Program Files"))/"Docker/Docker/resources/bin/docker.exe"
        if candidate.is_file():return str(candidate)
    raise SandboxError("Docker Desktop / Docker Engine absent. Installe-le avant les tests.")


def capture(args,timeout=8):
    try:
        p=subprocess.run(args,capture_output=True,text=True,errors="replace",timeout=timeout,
                         creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if p.returncode:raise SandboxError((p.stderr or p.stdout or "Docker indisponible")[:500])
        return p.stdout.strip()
    except (OSError,subprocess.TimeoutExpired) as exc:raise SandboxError("Docker ne répond pas.") from exc


def local_docker():
    exe=docker_exe()
    env_host=os.environ.get("DOCKER_HOST","")
    endpoint=capture([exe,"context","inspect","--format","{{.Endpoints.docker.Host}}"])
    # Contextes distants refusés : ne pas transmettre des chemins de projet à un daemon distant.
    def is_local(value):return value.startswith("unix:///") or value.lower().startswith("npipe:////./pipe/")
    if not is_local(endpoint) or (env_host and not is_local(env_host)):
        raise SandboxError("Atlas requiert un daemon Docker local Unix/Windows, pas un contexte TCP/SSH.")
    if capture([exe,"info","--format","{{.OSType}}"])!="linux":
        raise SandboxError("Sélectionne le moteur Docker de conteneurs Linux.")
    return exe


def prepare_status(runtime=None):
    try:
        exe=local_docker()
        images={}
        keys=[runtime] if runtime else RUNTIMES
        for key in keys:
            image=RUNTIMES[key]["image"]
            try:
                capture([exe,"image","inspect","--format","{{.Id}}",image])
                images[key]=True
            except SandboxError:images[key]=False
        return {"available":True,"images":images,"message":"Moteur Docker Linux local détecté."}
    except SandboxError as exc:
        return {"available":False,"images":{},"message":str(exc)}


def command(exe,runtime,project,name,cpus=1.5,memory_mb=768,deps=None,cmd=None):
    p=Path(project).resolve()
    # --mount interprets commas as separators; reject them in host project path.
    if "," in str(p) or "\n" in str(p):raise SandboxError("Chemin projet incompatible avec Docker (virgule).")
    v=RUNTIMES[runtime]
    return [exe,"run","--rm","--pull=never","--name",name,
            "--network=none","--read-only","--cap-drop=ALL","--security-opt=no-new-privileges:true",
            "--pids-limit=64",f"--memory={memory_mb}m",f"--memory-swap={memory_mb}m",f"--cpus={cpus}",
            "--user=65534:65534","--log-driver=none","--ulimit","nofile=256:256",
            "--tmpfs",f"/tmp:rw,nosuid,nodev,exec,size={v.get('tmp_mb',192)}m","--mount",f"type=bind,source={p},target=/workspace,readonly",
            *dep_args(runtime,deps),*[a for k,val in v.get("env",{}).items() for a in ("-e",f"{k}={val}")],
            "-w","/workspace","-e","HOME=/tmp","-e","PYTHONDONTWRITEBYTECODE=1","-e","GOCACHE=/tmp/go-cache",
            "-e","GOMODCACHE=/tmp/go-mod","-e","GOPROXY=off","-e","GOSUMDB=off","-e","CARGO_NET_OFFLINE=true",
            "--entrypoint",(cmd or v["command"])[0],v["image"],*python_args(runtime,(cmd or v["command"])[1:],deps)]


def python_args(runtime,args,deps):
    # -I ignorerait PYTHONPATH : avec des bibliothèques installées, -s garde l'isolement du site utilisateur.
    if runtime=="python" and deps:return ["-s" if a=="-I" else a for a in args]
    return list(args)


def dep_args(runtime,deps):
    """Monte en lecture seule les bibliothèques installées pour ce projet (phase sans réseau)."""
    if not deps:return []
    d=Path(deps).resolve()
    if "," in str(d) or not d.is_dir():raise SandboxError("Dossier de bibliothèques invalide.")
    env=DEPS[runtime]["env"] if runtime in DEPS else {}
    return ["--mount",f"type=bind,source={d},target=/deps,readonly",*[a for k,val in env.items() for a in ("-e",f"{k}={val}")]]


def run_tests(runtime,project,*,timeout=90,cancel=None,hw=None,deps=None,cmd=None):
    if runtime not in RUNTIMES:raise SandboxError("Runtime inconnu.")
    exe=local_docker();image=RUNTIMES[runtime]["image"]
    # Fixer l'image choisie à son ID local immuable avant lancement.
    try:image_id=capture([exe,"image","inspect","--format","{{.Id}}",image])
    except SandboxError as exc:raise SandboxError(f"Image {image} absente. Lance PREPARER_TESTS.bat.") from exc
    if not re.fullmatch(r"sha256:[a-f0-9]{64}",image_id):raise SandboxError("ID image Docker inattendu.")
    hw=hw or {}
    free=float(hw.get("ram_free",hw.get("ram",8)) or 0)
    if 0<free<1.6:raise SandboxError("Mémoire disponible insuffisante pour lancer les tests.")
    memory_mb=max(1024 if free>=5 else 512,RUNTIMES[runtime].get("memory_min",0))
    cpus=round(min(2.0,max(0.5,(hw.get("cores",4) or 4)/2)),1)
    name="atlas-test-"+uuid.uuid4().hex
    args=command(exe,runtime,project,name,cpus,memory_mb,deps,cmd)
    args[args.index(image)]=image_id
    timeout=max(timeout,180 if RUNTIMES[runtime].get("memory_min") else timeout)
    start=time.monotonic();tail=bytearray();cut=False
    def read_output(stream):
        nonlocal cut
        try:
            while True:
                chunk=stream.read(4096)
                if not chunk:break
                tail.extend(chunk)
                if len(tail)>MAX_LOG:
                    del tail[:len(tail)-MAX_LOG];cut=True
        except OSError:pass
    p=None;reader=None;reason="";exitcode=None
    try:
        p=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                           creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        reader=threading.Thread(target=read_output,args=(p.stdout,),daemon=True);reader.start()
        while p.poll() is None:
            if cancel and cancel.is_set():reason="annulé";break
            if time.monotonic()-start>=timeout:reason="délai dépassé";break
            time.sleep(.15)
        if reason:
            # Supprimer explicitement le conteneur, pas uniquement le client docker.
            try:subprocess.run([exe,"rm","-f",name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=12,
                               creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            except (OSError,subprocess.TimeoutExpired):pass
            if p.poll() is None:p.kill()
        exitcode=p.wait(timeout=10)
        reader.join(timeout=3)
    except (OSError,subprocess.TimeoutExpired) as exc:
        reason="erreur Docker : "+str(exc)[:200]
    finally:
        if p and p.poll() is None:
            try:subprocess.run([exe,"rm","-f",name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=12,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            except Exception:pass
            p.kill()
        if p and p.stdout and (not reader or not reader.is_alive()):p.stdout.close()
    log=("… sortie précédente tronquée …\n" if cut else "")+bytes(tail).decode("utf-8","replace")
    empty_tests=(runtime=="python" and not re.search(r"Ran [1-9][0-9]* tests?",log)) or (runtime in ("javascript","typescript") and not re.search(r"# tests [1-9][0-9]*\b",log)) or (runtime=="go" and "[no test files]" in log) or (runtime=="rust" and "running 0 tests" in log)
    if empty_tests and exitcode==0 and not reason and cmd is None:reason="aucun test détecté"
    if exitcode==125 and not reason:reason="échec d'infrastructure Docker"
    return {"passed":exitcode==0 and not reason,"exit_code":exitcode,"log":log,"reason":reason,
            "seconds":round(time.monotonic()-start,2),"image":image,"image_id":image_id,
            "memory_mb":memory_mb,"cpus":cpus}

# Exécution directe d'un bloc de code du chat (v0.8.6) : mêmes protections que les tests
# (aucun réseau, lecture seule, utilisateur sans droits, mémoire/CPU/processus limités).
RUN={
    "python":("main.py",["python","-I","-B","-u","main.py"]),
    "javascript":("main.js",["node","main.js"]),
    "typescript":("main.ts",["node","--experimental-strip-types","--disable-warning=ExperimentalWarning","main.ts"]),
    "c":("main.c",["sh","-c","cc -std=c17 -O1 -Wall main.c -o /tmp/atlas-run -lm && /tmp/atlas-run"]),
    "cpp":("main.cpp",["sh","-c","c++ -std=c++20 -O1 -Wall main.cpp -o /tmp/atlas-run && /tmp/atlas-run"]),
    "rust":("main.rs",["sh","-c","rustc --edition=2021 main.rs -o /tmp/atlas-run && /tmp/atlas-run"]),
    "go":("main.go",["sh","-c","go build -o /tmp/atlas-run main.go && /tmp/atlas-run"]),
    "java":("Main.java",["sh","-c","javac -d /tmp/classes Main.java && java -cp /tmp/classes Main"]),
    "ruby":("main.rb",["ruby","main.rb"]),
    "php":("main.php",["php","main.php"]),
    "bash":("main.sh",["bash","main.sh"]),
    "perl":("main.pl",["perl","main.pl"]),
    "julia":("main.jl",["julia","--startup-file=no","main.jl"]),
    "r":("main.R",["Rscript","main.R"]),
    "elixir":("main.exs",["elixir","main.exs"]),
    "dart":("main.dart",["dart","main.dart"]),
    "swift":("main.swift",["sh","-c","swiftc /workspace/main.swift -module-cache-path /tmp/mc -o /tmp/atlas-run && /tmp/atlas-run"]),
    "haskell":("Main.hs",["sh","-c","ghc -outputdir /tmp/o -o /tmp/atlas-run /workspace/Main.hs && /tmp/atlas-run"]),
}
ALIASES={"py":"python","python3":"python","js":"javascript","node":"javascript","ts":"typescript","c++":"cpp","cc":"cpp",
         "rs":"rust","golang":"go","rb":"ruby","sh":"bash","shell":"bash","pl":"perl","jl":"julia","ex":"elixir","exs":"elixir","hs":"haskell"}


def runtime_for(language):
    lang=str(language or "").strip().lower()
    lang=ALIASES.get(lang,lang)
    if lang not in RUN:raise SandboxError(f"Exécution non disponible pour « {language or 'code sans langage'} ». Langages : "+", ".join(RUN)+".")
    return lang


def run_snippet(language,code,*,hw=None,timeout=60,cancel=None):
    """Exécute un programme complet (un fichier) dans le bac à sable et renvoie sa sortie."""
    import tempfile
    runtime=runtime_for(language)
    code=str(code)
    if not code.strip():raise SandboxError("Code vide.")
    if len(code)>200_000 or "\x00" in code:raise SandboxError("Code trop long ou binaire.")
    filename,cmd=RUN[runtime]
    with tempfile.TemporaryDirectory(prefix="atlas-run-") as d:
        if "," in d:raise SandboxError("Dossier temporaire incompatible avec Docker.")
        Path(d,filename).write_text(code,encoding="utf-8")
        os.chmod(d,0o755);os.chmod(Path(d,filename),0o644)
        r=run_tests(runtime,d,timeout=timeout,cancel=cancel,hw=hw,cmd=cmd)
    r["runtime"]=runtime;r["ok"]=r.pop("passed")
    return r


def pull_image(runtime):
    """Télécharge l'image Docker officielle d'un langage (seule étape avec réseau)."""
    runtime=runtime_for(runtime) if runtime not in RUNTIMES else runtime
    exe=local_docker();image=RUNTIMES[runtime]["image"]
    try:capture([exe,"image","inspect","--format","{{.Id}}",image]);new=False
    except SandboxError:new=True
    p=subprocess.run([exe,"pull",image],capture_output=True,text=True,errors="replace",timeout=1800,
                     creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if p.returncode:raise SandboxError("Téléchargement de "+image+" échoué : "+(p.stderr or p.stdout)[-400:])
    return {"image":image,"ok":True,"new":new}


def main():
    print("Atlas — préparation manuelle des environnements de tests Docker")
    try:
        exe=local_docker()
        choices=list(RUNTIMES)
        for i,k in enumerate(choices,1):print(f"{i}. {RUNTIMES[k]['label']} ({RUNTIMES[k]['image']})")
        print("A. Toutes les images (plusieurs Go)  |  Q. Quitter")
        selected=input("Choix : ").strip().lower()
        if selected=="q":return
        if selected=="a":keys=choices
        else:
            try:keys=[choices[int(selected)-1]] if 1<=int(selected)<=len(choices) else []
            except ValueError:keys=[]
        if not keys:raise SandboxError("Choix invalide.")
        images=list(dict.fromkeys(RUNTIMES[k]["image"] for k in keys))
        if input("Télécharger les images Docker officielles sélectionnées ? [o/N] ").strip().lower()!="o":return
        for image in images:
            print("Téléchargement :",image,flush=True)
            result=subprocess.run([exe,"pull",image])
            if result.returncode:raise SandboxError("Téléchargement échoué : "+image)
        print("Environnements disponibles. Ouvre Studio autonome dans Atlas.")
    except (SandboxError,KeyboardInterrupt) as exc:print("Arrêt :",exc)

if __name__=="__main__":main()


def install_deps(runtime,project,deps,cache,*,timeout=300,cancel=None):
    """Installe les bibliothèques déclarées par le projet dans ``deps`` (dossier hôte dédié au projet).

    Le conteneur a accès au réseau pour joindre les registres officiels, mais reste sans privilège,
    système de fichiers en lecture seule, projet monté en lecture seule et utilisateur sans droits.
    """
    if runtime not in DEPS:raise SandboxError("Bibliothèques à la demande non prises en charge pour ce langage.")
    exe=local_docker();image=RUNTIMES[runtime]["image"]
    p,d,c=Path(project).resolve(),Path(deps).resolve(),Path(cache).resolve()
    for x in (p,d,c):
        if "," in str(x) or "\n" in str(x):raise SandboxError("Chemin incompatible avec Docker (virgule).")
    d.mkdir(parents=True,exist_ok=True);c.mkdir(parents=True,exist_ok=True)
    spec=DEPS[runtime]
    name="atlas-deps-"+uuid.uuid4().hex
    # Réseau d'entreprise : proxy et autorité de certification facultatifs, transmis tels quels.
    extra=[]
    for k in ("HTTPS_PROXY","HTTP_PROXY","NO_PROXY","https_proxy","http_proxy","no_proxy"):
        if os.environ.get(k):extra+=["-e",f"{k}={os.environ[k]}"]
    ca=os.environ.get("ATLAS_DEPS_CA","")
    if ca and Path(ca).is_file() and "," not in ca:
        extra+=["--mount",f"type=bind,source={Path(ca).resolve()},target=/atlas-ca.pem,readonly","-e","PIP_CERT=/atlas-ca.pem",
                "-e","NODE_EXTRA_CA_CERTS=/atlas-ca.pem","-e","npm_config_cafile=/atlas-ca.pem"]
    args=[exe,"run","--rm","--pull=never","--name",name,"--read-only","--cap-drop=ALL","--security-opt=no-new-privileges:true",
          "--pids-limit=128","--memory=1024m","--memory-swap=1024m","--cpus=2","--user=65534:65534","--log-driver=none",
          "--tmpfs","/tmp:rw,nosuid,nodev,size=512m",
          "--mount",f"type=bind,source={p},target=/workspace,readonly","--mount",f"type=bind,source={d},target=/deps",
          "--mount",f"type=bind,source={c},target=/cache","-w","/workspace","-e","HOME=/tmp",
          *[a for k,v in spec["cache_env"].items() for a in ("-e",f"{k}={v}")],*extra,"--entrypoint",spec["install"][0],image,*spec["install"][1:]]
    start=time.monotonic()
    try:
        proc=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        while proc.poll() is None:
            if (cancel and cancel.is_set()) or time.monotonic()-start>timeout:
                subprocess.run([exe,"rm","-f",name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=12,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                proc.kill();break
            time.sleep(.2)
        out=proc.stdout.read().decode("utf-8","replace")[-MAX_LOG:] if proc.stdout else ""
        code=proc.wait(timeout=10)
    except (OSError,subprocess.TimeoutExpired) as exc:
        raise SandboxError("Installation impossible : "+str(exc)[:200])
    return {"ok":code==0,"exit_code":code,"log":out,"seconds":round(time.monotonic()-start,2)}
