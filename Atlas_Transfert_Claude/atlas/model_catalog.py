"""Catalogue local explicite. Aucun téléchargement ni exécution de dépôt arbitraire."""
import os
import shutil
import subprocess
import threading
from pathlib import Path
from .resources import CATALOG,model_profile
from .brain_config import BRAINS,prepared_base,free_disk
from .limits import read as read_limits
from .managed import read_status as managed_status
from .rig import status as rig_status

PROJECT=Path(__file__).resolve().parents[1]
def pipeline_python():
    return PROJECT/".venv_pipeline"/("Scripts/python.exe" if os.name=="nt" else "bin/python")

def ollama_folder():
    return Path(os.getenv("OLLAMA_MODELS") or Path.home()/".ollama"/"models")

def disk_free(path):
    p=Path(path).expanduser()
    while not p.exists() and p!=p.parent:p=p.parent
    return free_disk(p)

def local_fit(hw,gb):
    per=model_profile(hw,gb)
    # Plusieurs GPU d'un même PC peuvent être utilisés par Ollama.
    # Ne jamais ajouter les VRAM de PC distincts à ce budget.
    pooled=sum(max(0,float(g.get("free",0))-1)*.80 for g in hw.get("gpu",[]))
    return {**per,"fit":per["fit"] or gb<=pooled,
            "multi_gpu":not per["fit"] and gb<=pooled,
            "budget_gb":round(max(per["budget_gb"],pooled),1)}

def local_rows(hw,installed,available):
    from .model_learning import preview
    rows=[]
    for tag,m in CATALOG.items():
        fit=local_fit(hw,m["gb"])
        purpose="code" if "coder" in tag else "general"
        # Sélection déterministe, pas un score d'intelligence.
        rows.append({"id":tag,"name":tag,"backend":"ollama","label":m["label"],"purpose":purpose,
                     "gb":m["gb"],"rank":m["rank"],"moe":m["moe"],"vision":bool(m.get("vision")),"installed":tag in installed,
                     "disk_ok":tag in installed or available>=m["gb"]*1.12+2,"learning":preview(),**fit})
    return rows

def select(rows,purpose):
    fitting=[r for r in rows if r["purpose"]==purpose and not r.get("vision") and r["fit"] and r["disk_ok"]]
    return max(fitting,key=lambda r:(r["rank"],r["name"].startswith("qwen3:"),-r["gb"]),default=None)

class Catalog:
    def __init__(self,path,engine):
        self.path=Path(path);self.engine=engine;self.proc=None;self.key=None;self.install_root=None;self.lock=threading.RLock()
        self.log=self.path/"catalogue_pipeline.log"
        self.learning_check=None
    def root(self):
        return Path(read_limits(self.path)["model_root"] or self.path/"neuronal")
    def progress(self):
        result={"active":False,"message":""}
        if self.proc is not None:
            code=self.proc.poll()
            result={"active":code is None,"key":self.key,"message":"Téléchargement de checkpoint en cours." if code is None else
                    ("Checkpoint préparé." if code==0 and prepared_base(self.install_root,self.key) else "Préparation non confirmée. Consulte le journal.")}
            try:
                with self.log.open("rb") as f:
                    f.seek(max(0,self.log.stat().st_size-2500));result["log"]=f.read().decode("utf-8","replace")
            except OSError:pass
        return result
    def status(self,force=False):
        hw=self.engine.refresh_hardware(force=force)
        installed_items={x["name"]:x for x in self.engine.installed_ollama()}
        installed=set(installed_items)
        available=disk_free(ollama_folder())
        rows=local_rows(hw,installed,available)
        if self.learning_check:
            for row in rows:
                if row["installed"]:
                    row["learning"]=self.learning_check(installed_items[row["name"]],hw)
        root=self.root();space=disk_free(root)
        distributed=[{"id":key,"name":b["repo"],"backend":"pipeline","label":"Véritable MoE" if b["moe"] else "Dense",
                      "gb":b["disk"],"moe":b["moe"],"installed":prepared_base(root,key),"disk_ok":space>=b["disk"],
                      "description":"Checkpoint complet (budget disque prudent), plan distribué vérifié après préparation."}
                      for key,b in BRAINS.items()]
        return {"hardware":hw,"models":rows,"distributed":distributed,"recommended":{p:select(rows,p) for p in ("general","code")},
                "ollama_ready":self.engine.ready(),"pipeline_ready":pipeline_python().is_file(),
                "ollama_disk_free":available,"pipeline_disk_free":space,"pipeline_root":str(root),
                "download":dict(self.engine.download),"pipeline_download":self.progress(),
                "rig":rig_status(self.path),"cluster":managed_status(self.path)}
    def install(self,data):
        if data.get("confirm") is not True:raise ValueError("Autorise explicitement le téléchargement.")
        if data.get("backend","ollama")=="ollama":self.engine.ensure()   # v0.27.0 : le moteur arrêté démarre tout seul
        with self.lock:
            status=self.status(force=True)
            if status["download"]["active"] or status["pipeline_download"]["active"]:raise ValueError("Un téléchargement est déjà en cours. Attends la fin ou annule-le.")
            backend=data.get("backend","ollama");key=str(data.get("id","auto"))
            if backend=="ollama":
                if key=="auto":
                    row=status["recommended"].get(data.get("purpose","general"))
                else:row=next((x for x in status["models"] if x["id"]==key),None)
                if not row:raise ValueError("Aucun modèle correspondant ne rentre dans le budget estimé, ou modèle inconnu.")
                if row["installed"]:return {"model":row["id"],"installed":True}
                if not row["fit"] or not row["disk_ok"]:raise ValueError("Mémoire ou espace disque probablement insuffisant. Choisis un modèle plus léger.")
                self.engine.pull(row["id"])
                return {"model":row["id"],"started":True}
            if backend!="pipeline":raise ValueError("Moteur inconnu.")
            row=next((x for x in status["distributed"] if x["id"]==key),None)
            if not row:raise ValueError("Checkpoint distribué inconnu.")
            if row["installed"]:return {"model":row["name"],"installed":True}
            if not row["disk_ok"]:raise ValueError("Espace disque estimé insuffisant pour les poids complets.")
            exe=pipeline_python()
            if not exe.is_file():raise ValueError("Lance INSTALLER_DISTRIBUE.bat sur ce PC.")
            # Seule une commande définie par Atlas et un identifiant autorisé peuvent être lancés.
            root=self.root();root.mkdir(parents=True,exist_ok=True)
            with self.log.open("wb") as log:
                self.proc=subprocess.Popen([str(exe),"-m","atlas.pipeline","prepare","--base",key,"--root",str(root),"--atlas-data",str(self.path)],
                    cwd=PROJECT,stdin=subprocess.PIPE,stdout=log,stderr=log,
                    env=dict(os.environ,PYTHONUTF8="1",PYTHONUNBUFFERED="1",HF_HUB_OFFLINE="0",HF_HUB_DISABLE_TELEMETRY="1"),
                    creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                self.key=key;self.install_root=root
                try:self.proc.stdin.write(b"o\n");self.proc.stdin.close()
                except OSError:self.close();raise
            return {"model":row["name"],"started":True}
    def close(self):
        with self.lock:
            if self.proc and self.proc.poll() is None:
                self.proc.terminate()
                try:self.proc.wait(timeout=5)
                except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait(timeout=5)
