"""Bibliothèque sur disque/NAS. SQLite actif reste local; snapshots SQLite cohérents."""
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import threading
import time
from pathlib import Path
from .worker import secure_write
from .memory import LOCAL_SOURCES

DEFAULT={"enabled":False,"directory":"","location_kind":"local","interval_minutes":30,"budget_gib":100,"backup_database":False,"max_sources":10000}
def validate(data):
    directory=str(data.get("directory","")).strip();enabled=data.get("enabled") is True
    interval=int(data.get("interval_minutes",30));budget=float(data.get("budget_gib",100));sources=int(data.get("max_sources",10000))
    if not 5<=interval<=1440 or not 1<=budget<=100000 or not 250<=sources<=1000000:
        raise ValueError("Intervalle 5–1440 min, quota 1–100 000 Gio, 250–1 000 000 sources.")
    if enabled and (not directory or not Path(directory).is_absolute()):raise ValueError("Chemin absolu du disque ou du partage monté obligatoire.")
    kind=str(data.get("location_kind","local"))
    if kind not in ("local","nas"):raise ValueError("Support inconnu.")
    return {"enabled":enabled,"directory":directory,"location_kind":kind,"interval_minutes":interval,"budget_gib":budget,"backup_database":data.get("backup_database") is True,"max_sources":sources}

def digest(raw):return hashlib.sha256(raw).hexdigest()
def atomic_file(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".atlas-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def safe_snapshot(db,dest):
    src=sqlite3.connect(str(db),timeout=30);dst=sqlite3.connect(str(dest))
    try:
        src.backup(dst,pages=128,sleep=.05)
        if dst.execute("PRAGMA quick_check").fetchone()[0]!="ok":raise RuntimeError("Snapshot SQLite invalide.")
    finally:dst.close();src.close()

class Vault:
    def __init__(self,path,memory):
        self.path=Path(path)/"vault.json";self.memory=memory;self.lock=threading.RLock();self.stop=threading.Event()
        self.cfg=dict(DEFAULT);self.result={};self.running=False;self.last=0;self.worker=None
        try:self.cfg.update(validate(json.loads(self.path.read_text(encoding="utf-8"))))
        except (OSError,ValueError,TypeError):pass
        self.memory.max_sources=self.cfg["max_sources"] if self.cfg["enabled"] else LOCAL_SOURCES
        self.thread=threading.Thread(target=self.schedule,daemon=True);self.thread.start()
    def configure(self,data):
        cfg=validate(data)
        with self.lock:
            if self.running:raise ValueError("Synchronisation en cours.")
            if cfg["enabled"]:
                root=Path(cfg["directory"])
                if not root.is_dir():raise ValueError("Dossier inaccessible. Monte d'abord le partage NAS.")
                dest=root/"AtlasVault";dest.mkdir(exist_ok=True)
                probe=dest/(".test-"+os.urandom(8).hex());atomic_file(probe,b"atlas");probe.unlink()
            secure_write(self.path,json.dumps(cfg,ensure_ascii=False,indent=2).encode())
            self.cfg=cfg;self.memory.max_sources=cfg["max_sources"] if cfg["enabled"] else LOCAL_SOURCES
            self.last=0
        return self.status()
    def status(self):
        with self.lock:return {"config":dict(self.cfg),"running":self.running,"last":self.last,"result":dict(self.result),"local_db_bytes":self.memory.db.stat().st_size if self.memory.db.exists() else 0}
    def trigger(self):
        with self.lock:
            if self.running:raise ValueError("Synchronisation en cours.")
            if not self.cfg["enabled"]:raise ValueError("Active et configure le stockage.")
            self.running=True
            self.worker=threading.Thread(target=self.run,args=(dict(self.cfg),),daemon=True);self.worker.start()
        return self.status()
    def schedule(self):
        while not self.stop.wait(5):
            with self.lock:
                due=self.cfg["enabled"] and not self.running and time.time()-self.last>=self.cfg["interval_minutes"]*60
            if due:
                try:self.trigger()
                except Exception:pass
    def run(self,cfg):
        result={"new_objects":0,"notes":0,"ok":False}
        try:
            root=Path(cfg["directory"])
            if not root.is_dir():raise OSError("Disque/NAS hors ligne ; base locale conservée.")
            dest=root/"AtlasVault";dest.mkdir(exist_ok=True)
            data=dest/"objects";data.mkdir(exist_ok=True)
            # Une seule instance Atlas écrit dans cette bibliothèque. Sur SMB, pas de DB ouverte à distance.
            used=sum(p.stat().st_size for p in dest.rglob("*") if p.is_file() and not p.is_symlink())
            limit=int(cfg["budget_gib"]*1024**3)
            def allowance(n):
                if used+n>limit or shutil.disk_usage(root).free<n+64*1024**2:raise OSError("Quota ou espace disponible insuffisant ; bibliothèque locale intacte.")
            catalog=[]
            with self.memory.connect() as conn:
                rows=conn.execute("SELECT n.id,n.title,n.text,n.kind,n.updated,l.url AS source FROM notes n LEFT JOIN learned l ON l.note=n.id ORDER BY n.id")
                for row in rows:
                    if self.stop.is_set():raise InterruptedError("Arrêt Atlas.")
                    obj=dict(row);raw=json.dumps(obj,ensure_ascii=False,sort_keys=True).encode();key=digest(raw);p=data/key[:2]/(key+".json")
                    if not p.exists():
                        allowance(len(raw));atomic_file(p,raw);used+=len(raw);result["new_objects"]+=1
                    catalog.append({"id":obj["id"],"sha256":key,"title":obj["title"],"kind":obj["kind"]})
            raw=json.dumps({"format":1,"updated":time.time(),"notes":catalog},ensure_ascii=False).encode()
            allowance(len(raw));atomic_file(dest/"catalog.json",raw);result["notes"]=len(catalog)
            # Versions distribuées acceptées, sans les fichiers de corrections d'entraînement.
            adapter_root=self.memory.db.parent/"distributed_versions"
            result["adapters"]=0
            if adapter_root.is_dir():
                for v in adapter_root.iterdir():
                    if not v.is_dir() or len(v.name)!=32 or any(c not in "0123456789abcdef" for c in v.name):continue
                    try:
                        man=json.loads((v/"manifest.json").read_text())
                        if not man["validation"]["accepted"]:continue
                    except (OSError,ValueError,KeyError):continue
                    target=dest/"adapters"/v.name
                    if (target/"manifest.json").is_file():continue
                    target.mkdir(parents=True,exist_ok=True)
                    for i,row in enumerate(man["shards"]):
                        name=f"stage-{i}.safetensors"
                        if row["file"]!=name:raise ValueError("Nom d'adaptateur inattendu.")
                        raw=(v/name).read_bytes()
                        if digest(raw)!=row["sha256"]:raise ValueError("Adaptateur local altéré.")
                        allowance(len(raw));atomic_file(target/name,raw);used+=len(raw)
                    raw=(v/"manifest.json").read_bytes();allowance(len(raw));atomic_file(target/"manifest.json",raw);used+=len(raw);result["adapters"]+=1
            if cfg["backup_database"]:
                with tempfile.TemporaryDirectory(dir=self.memory.db.parent) as temp:
                    tmp=Path(temp)/"atlas.sqlite3";safe_snapshot(self.memory.db,tmp)
                    allowance(tmp.stat().st_size)
                    stage=dest/(".snapshot-"+os.urandom(8).hex())
                    try:
                        with tmp.open("rb") as src,stage.open("wb") as out:shutil.copyfileobj(src,out,8*1024**2);out.flush();os.fsync(out.fileno())
                        os.replace(stage,dest/"latest.sqlite3")
                    finally:
                        if stage.exists():stage.unlink()
                result["snapshot"]="latest.sqlite3"
            result.update(ok=True,used_gib=round(used/1024**3,4),free_gib=round(shutil.disk_usage(root).free/1024**3,2))
        except Exception as exc:result["error"]=str(exc)[:500]
        finally:
            with self.lock:self.running=False;self.last=time.time();self.result=result
    def close(self):
        self.stop.set();self.thread.join(timeout=2)
        if self.worker:self.worker.join(timeout=2)


def restore_documents(source,dest):
    """Reconstruit une nouvelle bibliothèque locale, sans écraser un Atlas existant."""
    from .memory import Memory,chunks
    source=Path(source);dest=Path(dest)
    if dest.exists():raise ValueError("Choisis un nouveau fichier SQLite, jamais une base active.")
    catalog=json.loads((source/"catalog.json").read_text(encoding="utf-8"))
    memory=Memory(dest);count=0
    with memory.connect() as c:
        for entry in catalog["notes"]:
            key=entry["sha256"]
            if len(key)!=64 or any(ch not in "0123456789abcdef" for ch in key):raise ValueError("Empreinte invalide.")
            raw=(source/"objects"/key[:2]/(key+".json")).read_bytes()
            if digest(raw)!=key:raise ValueError("Objet documentaire altéré.")
            doc=json.loads(raw);nid=c.execute("INSERT INTO notes(title,text,kind,updated) VALUES(?,?,?,?)",(doc["title"],doc["text"],doc["kind"],doc["updated"])).lastrowid
            c.executemany("INSERT INTO pieces(note,text) VALUES(?,?)",[(nid,p) for p in chunks(doc["text"])])
            if doc.get("source"):c.execute("INSERT INTO learned(url,note,digest,retrieved) VALUES(?,?,?,?)",(doc["source"],nid,key,doc["updated"]))
            count+=1
    return count

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description="Restaurer la bibliothèque documentaire vers une nouvelle base locale.")
    parser.add_argument("--source",type=Path,required=True,help="Dossier AtlasVault")
    parser.add_argument("--destination",type=Path,required=True,help="Nouveau fichier SQLite")
    args=parser.parse_args()
    print(restore_documents(args.source,args.destination),"documents restaurés.")
