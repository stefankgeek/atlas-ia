"""Veille documentaire automatique, sur thèmes et domaines explicitement choisis.
Aucun code téléchargé n'est exécuté ; les pages deviennent des données RAG avec provenance.
"""
import json
import random
import re
import threading
import time
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit

from .assistant import clean_query
from .web import search,read_page,host_allowed,fetch
from .worker import secure_write

DEFAULT={"enabled":False,"topics":[],"domains":[],"interval_minutes":60,"pages_per_cycle":20,"deep":True,"images":True,"pages_per_site":10,"last_run":0}


MAX_TOPICS=100
MAX_DOMAINS=500
MAX_PAGES=100
DEEP_PAGES=20   # pages par cycle, au moins, au premier passage à la lecture approfondie
DOMAIN_RE=re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")


def domain_of(value):
    """Accepte « docs.python.org », « https://docs.python.org/3/ » ou « www.site.fr/page » ; renvoie l'hôte."""
    d=str(value).strip().lower()
    if "://" in d:d=urlsplit(d).hostname or ""
    d=d.split("/")[0].split("?")[0].split("#")[0].split(":")[0].rstrip(".")
    return d


def validate(data):
    topics=data.get("topics",[])
    domains=data.get("domains",[])
    if isinstance(topics,str):topics=topics.splitlines()
    if isinstance(domains,str):domains=domains.splitlines()
    if not isinstance(topics,list) or not isinstance(domains,list):raise ValueError("Thèmes et domaines : listes attendues.")
    topics=[" ".join(str(t).split()) for t in topics if str(t).strip()]
    topics=list(dict.fromkeys(topics))
    if len(topics)>MAX_TOPICS:raise ValueError(f"{len(topics)} thèmes saisis : {MAX_TOPICS} maximum.")
    for t in topics:
        if len(t)>200:raise ValueError(f"Thème trop long (200 caractères maximum) : « {t[:40]}… »")
        if clean_query(t)!=t:raise ValueError(f"Thème refusé car il ressemble à une donnée personnelle ou un secret : « {t[:40]} »")
    result=[]
    for value in domains:
        d=domain_of(value)
        if not d:continue
        if not DOMAIN_RE.fullmatch(d):
            raise ValueError(f"« {str(value)[:60]} » n'est pas un nom de domaine public (exemple : docs.python.org).")
        if d not in result:result.append(d)
    if len(result)>MAX_DOMAINS:raise ValueError(f"{len(result)} domaines saisis : {MAX_DOMAINS} maximum.")
    try:interval=int(data.get("interval_minutes",60));pages=int(data.get("pages_per_cycle",DEFAULT["pages_per_cycle"]));depth=int(data.get("pages_per_site",DEFAULT["pages_per_site"]))
    except (TypeError,ValueError):raise ValueError("Intervalle, pages par cycle et pages par site : nombres entiers attendus.")
    if not 15<=interval<=10080:raise ValueError(f"Intervalle {interval} min : choisis entre 15 et 10080 minutes.")
    if not 1<=pages<=MAX_PAGES:raise ValueError(f"{pages} pages par cycle : choisis entre 1 et {MAX_PAGES}.")
    if not 1<=depth<=MAX_PAGES:raise ValueError(f"{depth} pages par site : choisis entre 1 et {MAX_PAGES}.")
    if data.get("enabled") and not topics:raise ValueError("Pour activer la veille, ajoute au moins un thème.")
    if data.get("enabled") and not result:raise ValueError("Pour activer la veille, ajoute au moins un domaine.")
    return {"enabled":bool(data.get("enabled")),"topics":topics,"domains":result,
            "interval_minutes":interval,"pages_per_cycle":pages,
            "deep":data.get("deep") is not False,"images":data.get("images") is not False,"pages_per_site":depth}


def _words(text):
    return {w for w in re.findall(r"[a-z0-9àâçéèêëîïôûùüÿœ+#]{3,}",text.lower())}


def _robots(domain):
    """Règles Disallow pour tous les robots et adresses des sitemaps, depuis robots.txt."""
    disallow,maps=[],[]
    try:_,_,body=fetch(f"https://{domain}/robots.txt",max_bytes=512*1024,allowed_hosts=[domain])
    except Exception:return disallow,maps
    applies=False
    for line in body.decode("utf-8","replace").splitlines():
        k,_,v=line.partition(":");k=k.strip().lower();v=v.strip()
        if k=="user-agent":applies=v=="*"
        elif k=="disallow" and applies and v:disallow.append(v)
        elif k=="sitemap" and v.startswith("https://"):maps.append(v)
    return disallow,maps


def explore(topic,domain,max_results=5):
    """Sans moteur de recherche : sitemap du site (ou liens de sa page d'accueil), classés selon le thème.
    robots.txt est respecté ; seules des pages du domaine choisi sont proposées."""
    disallow,maps=_robots(domain)
    urls=[]
    for sm in (maps or [f"https://{domain}/sitemap.xml"])[:3]:
        try:
            _,_,body=fetch(sm,max_bytes=6*1024*1024,allowed_hosts=[domain])
            locs=re.findall(r"<loc>\s*([^<\s]+)\s*</loc>",body.decode("utf-8","replace"))
            subs=[u for u in locs if u.endswith(".xml")][:3]
            urls+=[u for u in locs if not u.endswith(".xml")]
            for sub in subs:
                try:
                    _,_,b2=fetch(sub,max_bytes=6*1024*1024,allowed_hosts=[domain])
                    urls+=re.findall(r"<loc>\s*([^<\s]+)\s*</loc>",b2.decode("utf-8","replace"))
                except Exception:continue
        except Exception:continue
    if not urls:
        try:
            final,_,body=fetch(f"https://{domain}/",allowed_hosts=[domain])
            for href in re.findall(r"href=[\"']([^\"'#]+)",body.decode("utf-8","replace")):
                urls.append(urljoin(final,href))
        except Exception as exc:raise ValueError(f"site injoignable ({str(exc)[:120]})") from exc
    want=_words(topic)
    seen,ranked=set(),[]
    for u in urls:
        u=canonical(u)
        path=urlsplit(u).path or "/"
        if u in seen or not host_allowed(u,[domain]) or any(path.startswith(d) for d in disallow):continue
        if re.search(r"\.(?:png|jpe?g|gif|svg|css|js|zip|exe|mp4|mp3|woff2?)$",path,re.I):continue
        seen.add(u)
        score=len(want & _words(u.replace("-"," ").replace("_"," ").replace("/"," ")))
        ranked.append((score,-len(path),u))
    ranked.sort(reverse=True)
    return [{"url":u,"title":u,"text":"","kind":"exploration"} for _,_,u in ranked[:max_results]]


def find(topic,domain,max_results=5):
    """Recherche restreinte au domaine, puis recherche libre filtrée, puis exploration directe du site
    (sitemap) si les moteurs de recherche ne répondent pas ou ne trouvent rien."""
    error=None
    try:
        rows=[r for r in search(f"site:{domain} {topic}",max_results=max_results) if host_allowed(r["url"],[domain])]
        if rows:return rows
        rows=[r for r in search(f"{topic} {domain}",max_results=max_results*2) if host_allowed(r["url"],[domain])][:max_results]
        if rows:return rows
    except Exception as exc:error=exc
    try:
        rows=explore(topic,domain,max_results)
    except ValueError as exc:
        raise ValueError(f"recherche impossible ({error}) et {exc}" if error else str(exc)) from exc
    if rows or not error:return rows
    raise error


def canonical(url):
    p=urlsplit(url)
    return urlunsplit((p.scheme,p.netloc,p.path,p.query,""))


class Learner:
    def __init__(self,path,memory):
        self.path=Path(path)/"learning.json";self.memory=memory
        self.lock=threading.RLock();self.stop=threading.Event()
        self.cancel_cycle=threading.Event()
        self.config=dict(DEFAULT);self.running=False;self.last_result={};self.generation=0;self.cursor=0
        self.history=[]
        self.no_model=lambda:False
        self.power=self.calm=None   # v0.68.0 : « Configuration » et « Garder Windows fluide », branchés par le serveur
        self.empty=0                # cycles de suite sans rien de nouveau : « Extrême » espace alors ses recherches
        self.study=None   # branché par le serveur (veille.TopicLearner) : lecture approfondie ; sans lui, simple collecte
        if self.path.is_file():
            try:
                raw=json.loads(self.path.read_text(encoding="utf-8"))
                if "deep" not in raw:raw["pages_per_cycle"]=max(DEEP_PAGES,int(raw.get("pages_per_cycle",0)))   # réglages d'avant la lecture approfondie
                self.config.update(validate(raw))
                self.config["last_run"]=float(raw.get("last_run",0))
                self.cursor=int(raw.get("cursor",0))
                self.last_result=dict(raw.get("last_result") or {})
                self.history=list(raw.get("history") or [])[-20:]
            except (OSError,ValueError,TypeError):
                self.config=dict(DEFAULT)
        self.thread=threading.Thread(target=self._scheduler,daemon=True)
        self.thread.start()
    def save(self):
        secure_write(self.path,json.dumps({**self.config,"cursor":self.cursor,"last_result":self.last_result,
                                           "history":self.history[-20:]},ensure_ascii=False,indent=2).encode())
    def configure(self,data):
        new=validate(data)
        with self.lock:
            self.generation+=1
            self.cancel_cycle.set()
            self.config={**new,"last_run":time.time()}
            self.cursor=0
            self.save()
        if self.study:self.study.retain(new)
        return self.status()
    def status(self):
        with self.lock:
            return {**self.config,"running":self.running,"stopping":self.running and self.cancel_cycle.is_set(),"last_result":dict(self.last_result),
                    "history":list(self.history[-20:]),"stored_sources":self.memory.learned_stats(),
                    "limits":{"topics":MAX_TOPICS,"domains":MAX_DOMAINS,"pages":MAX_PAGES}}
    def test(self,data=None):
        """Essai immédiat, sans rien enregistrer : une recherche par domaine pour le premier thème."""
        cfg=validate({**self.config,**(data or {}),"enabled":False})
        if not cfg["topics"] or not cfg["domains"]:raise ValueError("Ajoute au moins un thème et un domaine pour tester.")
        topic=cfg["topics"][0];rows=[]
        for domain in cfg["domains"][:6]:
            try:
                found=find(topic,domain,max_results=3)
                rows.append({"domain":domain,"ok":bool(found),"results":[{"url":r["url"],"title":r["title"]} for r in found],
                             "message":f"{len(found)} résultat(s)" if found else "Aucun résultat sur ce domaine pour ce thème."})
            except Exception as exc:rows.append({"domain":domain,"ok":False,"results":[],"message":str(exc)[:250]})
        return {"topic":topic,"rows":rows}
    def trigger(self):
        with self.lock:
            if self.running:raise ValueError("Un cycle est déjà en cours.")
            if self.power and self.power.paused:raise ValueError("Tout est arrêté : appuie d'abord sur « Reprendre ».")
            if not self.config["topics"] or not self.config["domains"]:
                raise ValueError("Enregistre d'abord des thèmes et des domaines.")
            if not self.no_model() and self.config["deep"] and self.study and self.study.busy():
                raise ValueError("Atlas lit encore les pages du cycle précédent. Le suivant partira après.")
            self.running=True
            self.cancel_cycle.clear()
            snapshot=dict(self.config);generation=self.generation
            threading.Thread(target=self._run,args=(snapshot,generation),daemon=True).start()
        return self.status()
    def _gives_way(self):
        share=getattr(self.calm,"share",None)
        return bool(share and share.yields())

    def due(self,now):
        """Un cycle automatique doit partir. « Extrême » les enchaîne, sauf quand il ne trouve plus rien : de 1 minute à 1 heure d'attente."""
        c,power=self.config,self.power
        if self.running or power and power.paused:return False
        if power and power.extreme and not self._gives_way():return bool(c["topics"] and c["domains"]) and now-c["last_run"]>=min(3600,60*2**self.empty)
        if self._gives_way():return False   # v0.75.1 : index en cours, ou mémoire vive presque pleine
        if not c["enabled"] or now-c["last_run"]<c["interval_minutes"]*60:return False
        return not (power and self.calm and power.idle_only("web") and self.calm.in_use())
    def _breathe(self,seconds):
        """Repos après une page, selon l'intensité choisie. La lecture par l'IA a le sien (EngineShare.pace)."""
        if self.power:self.cancel_cycle.wait(self.power.rest(seconds,"web",card=False))
    def _scheduler(self):
        while not self.stop.wait(2):
            with self.lock:
                due=self.due(time.time())
                if due:
                    try:self.trigger()
                    except Exception:pass
    def _run(self,cfg,generation):
        counts={"added":0,"updated":0,"duplicate":0,"full":0,"errors":[],"read":0}
        try:
            pairs=[(t,d) for t in cfg["topics"] for d in cfg["domains"]]
            # Ordre mélangé mais stable (même graine pour une même configuration) : chaque cycle varie
            # thèmes et domaines au lieu de parcourir 200 sites pour un seul thème.
            random.Random(len(cfg["topics"])*100003+len(cfg["domains"])).shuffle(pairs)
            # Rotation persistante : tous les thèmes/domaines finissent par être traités.
            with self.lock:start=self.cursor%len(pairs)
            pairs=pairs[start:]+pairs[:start]
            seen=set();visited=0;spent=0
            budget=min(len(pairs),max(4,cfg["pages_per_cycle"]))
            deep=not self.no_model() and cfg["deep"] and self.study is not None and self.study.ready()   # sans IA locale : collecte simple
            counts["deep"]=bool(deep);counts["collecte_sans_llm"]=not deep;counts["planned"]=0
            for topic,domain in pairs[:budget]:
                if self.cancel_cycle.is_set() or self.stop.is_set() or max(counts["read"],counts["planned"])>=cfg["pages_per_cycle"]:break
                visited+=1
                if visited>1:self._breathe(spent)
                begin=time.monotonic()
                try:rows=find(topic,domain)
                except Exception as exc:counts["errors"].append(f"{domain} · {topic} : {str(exc)[:220]}");continue
                finally:spent=time.monotonic()-begin
                if not rows:counts["empty"]=counts.get("empty",0)+1;continue
                if deep:
                    try:
                        with self.study.lock:   # un arrêt demandé pendant la recherche : rien n'est mis en lecture après lui
                            if self.cancel_cycle.is_set() or self.stop.is_set():break
                            counts["planned"]+=self.study.add_visit(topic,domain,[r["url"] for r in rows],min(cfg["pages_per_site"],cfg["pages_per_cycle"]-counts["planned"]),cfg["images"])
                    except Exception as exc:counts["errors"].append(f"{domain} · {topic} : {str(exc)[:220]}")
                    continue
                for row in rows:
                    if self.cancel_cycle.is_set() or self.stop.is_set() or counts["read"]>=cfg["pages_per_cycle"]:break
                    try:
                        url=canonical(row["url"])
                        if url in seen or not host_allowed(url,[domain]):continue
                        seen.add(url)
                        counts["read"]+=1;begin=time.monotonic()
                        data=read_page(url,allowed_hosts=[domain],limit=None)
                        self._breathe(time.monotonic()-begin)
                        data["url"]=canonical(data["url"])
                        if self.cancel_cycle.is_set() or self.stop.is_set():break
                        result=self.memory.learn_source(data)
                        counts[result]+=1
                        if result=="full":break
                    except Exception as exc:counts["errors"].append(f"{row.get('url','')[:80]} : {str(exc)[:200]}")
                if counts["full"]:break
        except Exception as exc:counts["errors"].append(str(exc)[:250])
        finally:
            with self.lock:
                counts["cancelled"]=self.cancel_cycle.is_set() or self.stop.is_set()
                counts["time"]=time.time()
                counts["errors"]=counts["errors"][:8]
                if counts.get("empty") and not counts["read"] and not counts.get("planned") and not counts["errors"]:
                    counts["errors"].append("Aucun résultat de recherche : essaie des thèmes plus précis ou d'autres domaines (bouton Tester).")
                self.last_result=counts;self.running=False
                self.empty=0 if counts.get("planned") or counts["added"] or counts["updated"] else min(6,self.empty+1)
                self.history=(self.history+[{k:counts.get(k,0) for k in ("time","added","updated","duplicate","read","empty","planned")}|
                                            {"errors":len(counts["errors"])}])[-20:]
                if generation==self.generation:
                    self.config["last_run"]=time.time()
                    self.cursor=(self.cursor+locals().get("visited",0))%max(1,len(locals().get("pairs",[])))
                    try:self.save()
                    except OSError as exc:self.last_result["errors"].append(str(exc)[:200])
    def close(self):
        self.stop.set();self.cancel_cycle.set();self.thread.join(timeout=3)
