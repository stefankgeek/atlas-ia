"""Serveur d'interface local, sans écoute réseau externe."""
import argparse
import base64
import json
import os
import re
import secrets
import sys
import threading
import time
import webbrowser
from contextlib import nullcontext
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit, parse_qs

from .assistant import reply
from . import archives
from .archives import PasswordNeeded
from .memory import Memory, decode_file
from .ollama import OllamaError
from .brain import AtlasBrain
from .evolution import Evolution
from .cluster import Cluster
from .learner import Learner
from .studio import Studio
from .vault import Vault
from . import local_backend
from . import telechargement
from . import updater
from .limits import read as read_limits,save as save_limits
from .managed import read_config as managed_config,save_config as save_managed,read_status as managed_status
from .sandbox import RUNTIMES, DEPS, prepare_status
from .model_catalog import Catalog
from .rig import get_config as rig_config,save_config as save_rig,status as rig_status
from .skills import Library
from .skill_import import Importer
from .skill_select import Selector, context_block
from .tailles import SIZES, Deposits
from . import comprehension
from .routes import Clock, KINDS, key
from .skill_evolution import Evolver
from . import rappel
from .relecture import Reviewer
from .sens import Sense
from .evolutive.controller import Evolutive
from .setup_auto import Setup
from . import fidelite, reprise
from .files import CannotCreate, Files, build, card
from .dossiers import Folders
from .projects import Projects
from .online import Online, is_online, local_only
from .installed import Installed
from .routeur import Router, detect
from .uncensored import LEVELS, ask_first, choose, is_uncensored, stronger
from . import vision
from .page import wants_page
from .lessons import Lessons
from .neural_live import paquets

STATIC = Path(__file__).parent / "static"
DATA = Path(os.getenv("LOCALAPPDATA", Path.home() / ".local/share")) / "Atlas IA Local"
SCREEN = ("/app.js","/dossiers.js","/code.js","/agent.js","/acces.js","/telecharger.js","/atelier.js","/savoir.js","/puce.js","/parc.js","/voisins.js","/copies.js","/distance.js","/noyau.js","/creations.js","/creations.css","/ajouts.js","/ajouts.css","/conscience.js","/journaux.js","/fiches.js","/erreurs.js","/relire.js","/sens.js","/puissance.js","/puissance.css","/plugins.js","/plugins.css","/neural.js","/neural-page.js","/pouls.js","/style.css","/themes.css","/atelier.css","/parc.css","/noyau.css","/neural.css")   # fichiers de l'interface
PUCE = "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'"   # puces imitées : du calcul, sans aucun accès au réseau ni aux données
QUIET = {"/api/pouls","/api/neural","/api/neural/window","/api/neural/find","/api/neural/titre"}   # Atlas Neural Live ne se montre pas lui-même
MAX_BODY = 36 * 1024 * 1024   # un morceau de fichier encodé en base64 ; les gros fichiers arrivent en plusieurs (tailles.py)


class State:
    def __init__(self, path, autostart_setup=False):
        from .stockage import Storage, apply
        apply(path)   # v0.32.0 : dossier des IA d'Ollama choisi par la personne
        self.memory = Memory(path / "atlas.sqlite3")
        self.engine = AtlasBrain(path)
        self.online = Online(path, self.memory)   # v0.11.0 : coupé par défaut
        self.engine.online = self.online
        self.lessons = Lessons(self.memory)
        self.catalog = Catalog(path,self.engine)
        from .hub import Hub
        from .originals import Originals
        self.hub = Hub(path,self.engine)   # v0.28.0 : catalogue ouvert et mises à jour des IA
        self.originals = Originals(path,self.engine,self.hub)
        from .llamacpp import LlamaCpp
        self.llama = LlamaCpp(path,self.engine)   # v0.29.0 : second moteur
        self.token = secrets.token_urlsafe(32)
        self.chat_lock = threading.Lock()
        from .artifacts import Artifacts
        self.artifacts = Artifacts()
        from .page import Store
        self.pages = Store(self.memory)    # v0.45.0 : pages web retouchées
        self.stills = Artifacts()          # pages montrées en miniature : immobiles, sans script (v0.38.0)
        from .personal import PersonalMemory
        self.personal = PersonalMemory(self.memory)
        from .direction import Direction
        self.direction = Direction(self.memory)   # v0.13.0 : mission, objectifs et règles
        from .load import LoadMonitor
        self.load = LoadMonitor()   # charge CPU, GPU, RAM et VRAM de ce PC
        from .activity import Activity
        self.activity = Activity(path)   # v0.22.0 : ce que fait Atlas, en direct
        self.watcher = None
        from .speech import Speech
        self.speech = Speech(path,self.load.read)   # v0.22.0 : Kokoro ou Qwen3-TTS
        self.progress = ""
        self.using = None                      # v0.49.0 : agent, skills et IA de la dernière réponse
        self.last_error = ""
        self.path = path
        from .strata_updates import Maintenance
        self.strata_maintenance = Maintenance(path)
        self.cluster=Cluster(path)
        self.vault=Vault(path,self.memory,busy=self.chat_lock.locked)
        self.vault.say=lambda kind,text:self.activity.say(kind,text)
        self.learner=Learner(path,self.memory)
        from .background import EngineShare
        from .explorer import Explorer
        self.share=EngineShare(self.engine,self.chat_lock)   # le chat passe avant les tâches autonomes
        from .puissance import Power
        self.power=self.share.power=self.learner.power=Power(path)   # v0.68.0 : « Configuration »
        self.engine.threads=self.power.threads
        self.engine.card_space=self.load.card_space
        self.explorer=Explorer(path,self.memory,self.share,self.direction)   # v0.14.0
        from .site_web import SiteLearner
        self.sites=SiteLearner(path,self.memory,self.share)   # v0.37.0 : apprendre un site entier
        def eyes():
            seeing=self.engine.vision_models()
            return (self.router.eyes(seeing) or self.vision_model(seeing)) if seeing else ""
        self.sites.eyes=eyes;self.sites.engine_ready=lambda:bool(self.engine.tags())
        from .veille import TopicLearner
        self.topics=TopicLearner(path,self.memory,self.share)   # v0.41.0 : apprentissage web approfondi
        self.topics.eyes=eyes;self.topics.engine_ready=self.sites.engine_ready
        self.topics.after=lambda:self.sites.running   # le site choisi par la personne passe avant
        self.learner.study=self.topics
        self.evolution=Evolution(path,self.memory,self.engine,self.chat_lock,self.cluster)
        self.engine.evolution=self.evolution
        from .teacher import Teacher
        from .labo import Lab
        self.lab=Lab(path,self.memory,self.share,self.lessons)   # v0.17.0
        from .exam import Exam
        self.exam=Exam(path,self.memory,self.share,self.evolution)   # v0.16.0
        self.teacher=Teacher(path,self.memory,self.share,self.direction,self.online,self.lessons,self.evolution.experience,self.exam)   # v0.15.0
        from .erreurs import Erreurs
        self.mistakes=Erreurs(path,self.memory,self.share,self.evolution.experience)   # v0.70.0 : fiches et exercices tirés des corrections
        self.studio=Studio(path,self.engine,self.cluster,self.chat_lock,self.memory)
        self.studio.on_success=self.evolution.learn_project
        self.skills=Library(path)
        self.skill_import=Importer(path,self.skills)
        self.skill_select=Selector(path,self.skills,self.engine)
        self.skill_select.index.busy,self.skill_select.index.power=self.chat_lock.locked,self.power
        self.skills.on_change=self.skill_select.index.changed   # v0.70.0 : l'index suit les fiches modifiées
        def studio_skills(text):
            agent,chosen=self.skill_select.select(text,num_ctx=8192)
            used=([agent] if agent else [])+chosen
            guide=context_block(agent,chosen,8192) or ""
            rules=self.direction.context(limit=2000)[0]   # en tête : le Studio coupe la suite si c'est trop long
            return "\n\n".join(x for x in (rules,guide) if x),[{"id":x["id"],"name":x["name"]} for x in used]
        self.studio.skill_hook=studio_skills
        self.evolver=Evolver(path,self.skills,self.engine,self.chat_lock,self.skill_select)
        self.reviewer=Reviewer(path,self.share,self.skills,self.memory)   # v0.73.0 : relecture des fiches en masse
        self.sense=self.memory.sense=Sense(path,self.share,self.memory)   # v0.74.0 : index du contenu, mots et sens
        self.share.index=self.sense       # v0.75.1 : les autres travaux de fond attendent la fin d'un gros index
        from .acces_pc import Access
        from .apprendre_pc import Learner as PcLearner
        self.access=Access(path)   # v0.76.0 : disques et réseau ouverts par la personne, avec leurs protections
        self.pc_learner=PcLearner(path,self.share,self.memory,self.access)
        from .reprise_totale import Reprise
        self.reprise=Reprise(path,self)   # v0.88.0 : un seul bouton refait tout l'apprentissage
        self.sense.light=self.reprise.light
        self.pc_learner.after=lambda:self.reviewer.add_notes(kind="fiches")   # ses propres fiches sont relues : en double, douteuses…
        self.evolver.direction=lambda:self.direction.context(limit=2000)[0]
        self.explorer.crafter.evolver,self.explorer.crafter.library=self.evolver,self.skills   # v0.70.0 : skills tirés du web, avec leurs sources
        learn=self.studio.on_success
        def on_success(report,root):
            learn(report,root)
            self.learn_studio(report,root)
            self.evolver.from_studio(report,root)
        self.studio.on_success=on_success
        # Intelligence évolutive (ACEE, DNGE, ANRE, Guardian) : rien ne démarre sans activation explicite.
        self.evolutive=Evolutive(path,autostart=not self.power.paused)
        from .comprehension import Journal
        self.journal=Journal(path)   # v0.63.0 : des nombres par jour, jamais un texte
        self.explorer.allowed=self.sites.allowed=self.topics.allowed=self.teacher.allowed=self.lab.allowed=self.mistakes.allowed=self.reviewer.allowed=self.sense.allowed=self.pc_learner.allowed=lambda:self.evolutive.mode!="strict"
        for job in (self.reviewer,self.sense,self.pc_learner):job.thread.start()      # v0.75.1 : sans cela, rien ne reprenait seul après une fermeture, et une fiche créée attendait un clic
        self.learner.no_model=lambda:self.evolutive.mode=="strict"
        # Autodiagnostic au démarrage : réparations légères automatiques, le reste en un clic.
        self.files=Files(path)
        SIZES.load(path);self.deposits=Deposits(path)      # v0.88.0 : tailles choisies, et gros fichiers reçus en morceaux
        self.folders=Folders(self.files,self.deposits)
        self.memory.forget_files=self.files.forget
        from .mcp import Connectors
        self.connectors=Connectors(path,self.files.work)   # v0.9.7 : connecteurs MCP
        self.approval=None
        self.run_lock=threading.Lock()
        self.projects=Projects(self.memory,path,self.files.work)
        archives.HOME=path
        self.setup=Setup(path,self.engine,self.learner,self.evolutive,autostart=autostart_setup)
        def on_setup(text):
            if not str(text).startswith((">","WARNING","Looking in","Requirement already")):   # bavardage de pip : gardé dans le journal de réparation
                self.activity.say("atlas","Réparation : "+str(text).lstrip("— ").removeprefix("Réparation : "),repeat=2)
        self.setup.on_log=on_setup
        from .guide import Guide
        self.setup.catalog=self.catalog   # « Tout installer » choisit la même IA que le guide
        self.router=Router(path,self.engine);self.studio.router=self.router   # v0.31.0 : IA choisie selon la demande
        self.installed=Installed(self)   # v0.22.0 : « Mes IA installées »
        self.catalog.learning_check=self.hub.learning_check=self.installed.model_learning
        self.storage=self.engine.storage=Storage(self)   # v0.32.0
        from .protection import Protection
        self.protection=Protection(self)
        from .fluidite import Fluidity
        self.fluidity=self.evolution.calm=self.learner.calm=Fluidity(path,self.share)   # v0.57.0 : les tâches de fond laissent la place
        self.fluidity.power=self.evolution.power=self.power
        self.evolver.halted=self.skill_import.halted=lambda:self.power.paused
        from .neurolab import NeuralLab
        self.neurolab=NeuralLab(self)   # v0.33.0
        from .pcb import Workshop
        self.pcb=Workshop(self)   # v0.35.0 : Atelier PCB
        self.guide=Guide(path,self)   # v0.18.0 : « Premiers pas »
        from .plus import Plus
        from .telechargement import Downloads
        self.downloads=Downloads(path,self.files,self.projects)   # v0.44.0 : normal ou compressé, dossier choisi
        self.routes=None
        self.plus=Plus(self)   # v0.36.0 : agent, tâches, réflexes, Google, navigateur, téléphone, PC
        self.explorer.told=self.reprise.told=self.plus.notices.add
        self.agent=self.plus.agent;self.pc_sorter=self.plus.sorter
        from .parc import Parc
        self.parc=Parc(self)   # v0.48.0 : mini-datacenter
        self.parc.queue.done,self.parc.queue.handicap=self.evolutive.machine_run,self.evolutive.handicap   # v0.63.0 : durées par appareil
        self.plus.phone.compute=self.parc.page
        self.plus.phone.brain=self.parc.page_model
        from .briques import Briques
        self.briques=Briques(self)   # v0.63.0 : « Créations d'Atlas »
        from .fiches import Sheets
        self.fiches=Sheets(self)     # v0.80.0 : « Mes fiches »
        from .noyau import Core
        self.core=Core(self)   # v0.49.0 : ce PC, ses appareils et ce qu'ils font
        from .conscience import Awareness
        from .journaux import Journaux
        self.journaux=Journaux(self);self.activity.on_error=self.journaux.said   # v0.86.0 : quatre journaux, une page
        self.conscience=Awareness(self)   # v0.83.0 : ce qu'Atlas sait de son propre travail
        from .neural_live.carte import Live
        from .neural_live.fenetre import Window
        self.neural_live=Live(self);self.neural_window=Window()   # v0.59.0 : Atlas Neural Live
        from .pouls import Pulse
        self.pulse=Pulse(self.activity.say);self.pulse.start()   # v0.86.0 : remarque une fenêtre figée

        from .tableau import Scoreboard
        self.tableau=Scoreboard(path,self)   # v0.70.0 : Atlas et d'autres IA, mêmes questions à chaque version
        self.power.start(self)

    def uncensored_view(self,names=None):
        """Modèle sans refus du chat (v0.22.0) : taille adaptée à ce PC, recalculée à chaque lecture car le matériel peut changer."""
        from .gpu import load
        if names is None:names=self.engine.tags()
        hw,cpu=self.engine.refresh_hardware(),load(self.path)["device"]=="cpu"
        return {**choose(hw,set(names),cpu_only=cpu,preferred=self.hub.config()["libre"]),"stronger":stronger(hw,self.hub.selection()["models"],set(names),cpu)}

    def install_uncensored(self):
        """Télécharge la taille conseillée. L'interface a déjà demandé l'accord."""
        return self.install_model(self.uncensored_view()["recommended"])

    def vision_offer(self):
        """Modèle de vision conseillé pour ce PC (v0.25.0)."""
        from .gpu import load
        return vision.recommend(self.engine.refresh_hardware(),cpu_only=load(self.path)["device"]=="cpu")

    def vision_model(self,seeing):
        from .gpu import load
        return vision.pick(seeing,self.engine.refresh_hardware(),cpu_only=load(self.path)["device"]=="cpu")

    def install_model(self,row):
        from .model_catalog import disk_free,ollama_folder
        need=row["gb"]*1.12+2;free=disk_free(ollama_folder())
        if free<need:raise ValueError(f"Place insuffisante sur le disque : il faut environ {need:.0f} Go libres, il en reste {free:.0f}.")
        self.engine.pull(row["name"])
        return row

    def direction_view(self):
        """Page Direction : l'autonomie affichée est celle réellement réglée, aussi modifiable dans « Skills & agents »."""
        from .direction import AUTONOMY
        view=self.direction.view();level=self.evolver.config["level"]
        view["direction"]["autonomy"]=next(k for k,v in AUTONOMY.items() if v==level)
        view["measures"]=self.exam.objective_measures(view["direction"]["objectives"])   # v0.16.0
        return view

    def learn_studio(self,report,root):
        """Projet réussi écrit par une IA en ligne : le code, validé par ses tests, devient une leçon."""
        online=report.get("online")
        if not online or online.get("local") or not self.online.config["learn"]:return
        test=RUNTIMES[report["runtime"]]["test"]
        files=[p for p in sorted(Path(root).rglob("*")) if p.is_file() and not p.is_symlink() and p!=Path(root)/test]
        answer="\n\n".join(p.relative_to(root).as_posix()+" :\n```\n"+p.read_text(encoding="utf-8",errors="replace").strip()+"\n```" for p in files)
        self.lessons.add("Écris en "+RUNTIMES[report["runtime"]]["label"]+" : "+report["spec"],answer,source="studio",provider=online["provider"],
                         model=online["label"],verified=True,trainable=bool(online.get("trainable")) and not report.get("initial_code"))

    # ------------------------------------------------------------------ v0.81.0 : routes
    def answer_setup(self,cid,model,data):
        """Empreinte de ce qui change une réponse : IA, ton, direction, souvenirs, projet. Un seul changement, et la réponse gardée ne sert plus."""
        return key(model,data.get("persona","general"),self.direction.context(online=False,limit=4000)[0],self.personal.context(private=True),self.projects.project_of(cid) or "",bool(data.get("skills_mode","auto")!="off"))

    def keep_answer(self,cid,mid):
        """« Garder cette réponse » : acceptée si elle ouvre la discussion et ne dépend de rien qui change (page web, fichier, date, outil)."""
        rows=self.memory.messages(cid) if cid>0 else []
        refused=ValueError("Cette réponse dépend d'autre chose que ta question (discussion, page web, fichier ou date) : Atlas ne la garde pas.")
        if len(rows)<2 or rows[1]["id"]!=mid or rows[1]["role"]!="assistant":raise refused
        meta=rows[1].get("metadata") or {}
        question=rows[0]["content"]
        if not meta.get("llm") or meta.get("plain") is None or any(meta.get(k) for k in ("sources","query","tools","files","files_again","uncensored","online","image","team","plugins")):raise refused
        if comprehension.DATE.search(comprehension.plain(question)):raise refused
        self.routes.keep_answer(question,cid,mid,meta["plain"])

    def search_early(self,cid,user,clock):
        """Route « Recherches en même temps » : cherche dans la mémoire pendant le choix des skills. Rend de quoi attendre le résultat, ou None."""
        if not self.routes.arm("groupe","",clock):return None
        from . import conversation,rappel
        history=[h for h in self.memory.messages(cid) if not ((h.get("metadata") or {}).get("vision_offer") and not h["metadata"].get("model"))]
        query=conversation.contextual_query(user,history);box=[]
        def work():
            try:box.append(rappel.find(self.memory,user,query,history))
            except Exception:pass                            # la recherche habituelle prend le relais
        t=threading.Thread(target=work,daemon=True);t.start()
        def result(asked,seen):
            # Une discussion nettoyée entre-temps (langue) donne une autre recherche : celle-ci ne sert plus.
            if asked!=query or len(seen)!=len(history) or any(a["content"]!=b["content"] for a,b in zip(seen,history)):return None
            t.join(30);return box[0] if box else None
        return result

    def after_reply(self,job):
        """v0.72.0 : prend le moteur dès que la réponse est partie. Avant, la relecture partait pendant que la réponse tenait encore le verrou : elle
        abandonnait presque à chaque fois, et la mémoire personnelle restait vide. Un nouveau message passe devant (voir ``EngineShare``)."""
        for _ in range(20):
            if self.share.halted:return False
            if self.share.lend(job):return True
            time.sleep(.5)
        return False

    def refresh_project_memory(self,pid,model="auto"):
        """Mise à jour automatique de la mémoire d'un projet, dès que le moteur est libre."""
        job=SimpleNamespace(cut=False)
        if not self.after_reply(job):return
        try:
            name,_,_,_=self.engine.resolve(local_only(model))
            self.projects.refresh_memory(pid,self.engine,name)
        except Exception as exc:print("Mémoire de projet :",repr(exc),file=sys.stderr)
        finally:self.share.give(job);self.chat_lock.release()

    def refresh_personal(self,model="auto"):
        """Apprentissage automatique de la mémoire personnelle, dès que le moteur est libre."""
        job=SimpleNamespace(cut=False)
        if not self.after_reply(job):return
        try:
            name,_,_,_=self.engine.resolve(local_only(model))
            added=self.personal.learn(self.engine,name,self.evolutive.config.get("excluded_chats",[]))
            if added:self.activity.say("apprentissage","Souvenir retenu : "+str(len(added))+". À relire dans « Souvenirs ».",repeat=0)
        except Exception as exc:print("Mémoire personnelle :",repr(exc),file=sys.stderr)
        finally:self.share.give(job);self.chat_lock.release()

    def ask_approval(self,name,info,args):
        """Carte « Autoriser / Refuser » dans le chat : la génération attend la réponse (10 min au plus)."""
        ev=threading.Event()
        self.plus.notices.add("Atlas t'attend","Accord demandé pour « "+info["label"]+" ».",kind="accord")
        item={"id":secrets.token_hex(6),"once":info.get("once") is True,"label":info["label"],"tool":info["tool"],"arguments":args,"event":ev,"allow":False,"always":False}
        self.approval=item;before=self.progress
        self.progress="En attente de ton accord pour « "+info["label"]+" »…"
        cancel=getattr(self.engine,"cancel_event",None)
        try:
            for _ in range(1200):
                if ev.wait(0.5) or (cancel is not None and cancel.is_set()):break
        finally:
            self.approval=None;self.progress=before
        if item["allow"] and item["always"] and not item["once"]:
            try:self.connectors.update(info["server"],{"tool":info["tool"],"policy":"auto"})
            except Exception:pass
        return bool(item["allow"])

    def close(self):
        for cid in list(self.memory.brief):self.memory.delete_chat(cid)
        if self.watcher:self.watcher.stop.set()
        self.reprise.close()
        self.conscience.close()
        self.pulse.close();self.neural_window.close();self.neural_live.close()
        self.skill_select.index.close();self.reviewer.close();self.sense.close();self.pc_learner.close();self.pc_sorter.close()
        self.parc.close()
        self.plus.close()
        self.activity.close()
        try:self.connectors.close()
        except Exception:pass
        self.storage.cancel()
        self.neurolab.close()
        self.pcb.close()
        self.protection.close()
        self.fluidity.close()
        self.power.close()
        self.speech.close()
        self.evolutive.close()
        self.skill_import.close()
        self.evolver.close()
        self.learner.close()
        self.explorer.close()
        self.sites.close()
        self.topics.close()
        self.teacher.close()
        self.exam.close()
        self.mistakes.close()
        self.tableau.close()
        self.lab.close()
        self.vault.close()
        self.evolution.close()
        self.studio.cancel_event.set()
        self.catalog.close()
        self.engine.close()
        self.studio.close()


class AppServer(ThreadingHTTPServer):
    request_queue_size=64          # une page demande une vingtaine de fichiers à la fois : avec 5, Windows en refuse parfois un et l'écran reste mort
    daemon_threads = True
    allow_reuse_address = True


class Handler(BaseHTTPRequestHandler):
    server_version = "AtlasLocal/0.8"
    def log_message(self, fmt, *args):
        # Le terminal ne journalise pas les messages ou les URL des documents.
        if args and len(args)>1 and str(args[1]).startswith(("4","5")):
            super().log_message(fmt,*args)

    @property
    def state(self):
        return self.server.state

    def send_data(self, code, body, content_type, policy=None):
        path=urlsplit(self.path).path
        if path.startswith("/api/") and path not in QUIET:
            paquets.emit("PKT","serveur","s:interface",("Réponse à " if code<400 else f"Refus {code} à ")+path,body)
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        # Seuls les aperçus d'artefacts (politique dédiée) peuvent s'afficher dans un cadre d'Atlas.
        self.send_header("X-Frame-Options", "SAMEORIGIN" if policy else "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", policy or "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def file_preview(self, data):
        """Miniature d'un fichier de la discussion : {"image"} (adresse « data: »), {"page"} (page HTML immobile) ou {} (v0.38.0)."""
        from .miniatures import data_url, thumbnail, web_page
        files,fid=self.state.files,str(data.get("id") or "")
        try:name,raw=files.original(fid) if fid else build(str(data.get("name","")),str(data.get("content","")))
        except CannotCreate:return {}
        page=web_page(name,raw)
        if page:return {"page":"/artifact/fixe/"+self.state.stills.add("html",page,name,self.server.server_port)}
        image=files.thumb(fid) if fid else thumbnail(name,raw)
        return {"image":data_url(image)} if image else {}

    def project_folder(self, data):
        pid=data.get("project")
        return self.state.projects.folder(self.state.projects.get(int(pid))) if pid else None

    def project_post(self, action, data):
        pr=self.state.projects
        if action=="create":return pr.create(data)
        if action=="update":return pr.update(int(data["id"]),{k:v for k,v in data.items() if k!="id"})
        if action=="delete":return pr.delete(int(data["id"]),with_chats=data.get("with_chats") is True)
        if action=="chat/new":return {"id":pr.new_chat(int(data["project"]) if data.get("project") else None)}
        if action=="chat/move":return pr.move_chat(int(data["chat"]),int(data["project"]) if data.get("project") else None)
        if action=="file/add":
            raw,done=self.state.deposits.read(data,"fichier")
            meta=self.state.files.upload(str(data.get("name","")),"",str(data.get("password") or "") or None,raw=raw);done()
            return pr.add_file(int(data["project"]),self.state.files.get(meta["id"]))
        if action=="file/remove":return pr.remove_file(int(data["project"]),int(data["file"]))
        if action=="memory/refresh":
            if not self.state.share.claim():raise ValueError("Atlas est occupé : réessaie dans un instant.")
            try:
                name,_,_,_=self.state.engine.resolve(local_only(str(data.get("model","auto"))))
                return pr.refresh_memory(int(data["id"]),self.state.engine,name)
            finally:self.state.chat_lock.release()
        if action=="import":
            try:raw=base64.b64decode(str(data.get("data","")),validate=True)
            except ValueError as exc:raise ValueError("Fichier mal transmis.") from exc
            return pr.import_zip(raw)
        raise ValueError("Action de projet inconnue.")

    def json(self, data, status=200):
        self.send_data(status,json.dumps(data,ensure_ascii=False).encode("utf-8"),"application/json; charset=utf-8")

    def discard_body(self):
        """Lit le corps d'une demande refusée. Sinon la connexion est coupée avant que la réponse soit lue (WinError 10053)."""
        try:
            left = min(int(self.headers.get("Content-Length") or 0), 1 << 16)
            self.connection.settimeout(2)
            while left > 0 and (part := self.rfile.read1(left)):
                left -= len(part)
        except (OSError, ValueError):
            pass

    def authorized(self, mutation=False):
        expected = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get("Host", "") != expected:
            self.discard_body()
            self.json({"error":"Hôte non autorisé."},403); return False
        if mutation:
            if self.headers.get("Origin") != f"http://{expected}" or self.headers.get("X-Local-Token") != self.state.token:
                self.discard_body()
                self.json({"error":"Requête externe ou session expirée. Actualise Atlas."},403); return False
        return True

    def do_GET(self):
        if not self.authorized():
            return
        path = urlsplit(self.path).path
        if path in ("/","/neural") or path in SCREEN:
            name = {"/":"index.html","/neural":"neural.html"}.get(path) or path[1:]
            data = (STATIC/name).read_bytes()
            if path in ("/","/neural"):
                from . import interface
                if os.getenv("ATLAS_ESSAI")=="1":data = data.replace(b"<title>",b"<title>[Essai] ",1)
                data = interface.paint(data.replace(b"__ATLAS_TOKEN__",self.state.token.encode("ascii")),interface.load(self.state.path))
                if os.getenv("ATLAS_MOBILE")=="1":
                    data=data.replace(b'value="auto" selected>Automatique</option><option value="on">Forc',b'value="auto">Automatique</option><option value="on">Forc').replace(b'value="off">D',b'value="off" selected>D')
            self.send_data(200,data,{".html":"text/html",".js":"application/javascript",".css":"text/css"}[Path(name).suffix]+"; charset=utf-8",PUCE if name=="puce.js" else None)
            return
        if path == "/favicon.svg":
            self.send_data(200,(STATIC/"favicon.svg").read_bytes(),"image/svg+xml")
            return
        if path.startswith("/artifact/"):
            from .artifacts import STILL, csp
            still=path.startswith("/artifact/fixe/")
            doc=self.state.stills.get(path[len("/artifact/fixe/"):]) if still else self.state.artifacts.get(path[len("/artifact/"):])
            if doc is None:self.send_data(404,"Aperçu expiré : clique de nouveau sur Aperçu.".encode("utf-8"),"text/plain; charset=utf-8")
            else:self.send_data(200,doc,"text/html; charset=utf-8",STILL if still else csp(self.server.server_port))
            return
        if path.startswith("/ajout/"):
            # Une fonction ajoutée par Atlas (v0.89.0) : origine opaque, sans Internet.
            from .ajouts import FREE,POLICY
            doc=FREE.encode("utf-8") if path=="/ajout/libre" else self.state.plus.ajouts.pages.get(path[len("/ajout/"):])
            if doc is None:self.send_data(404,"Adresse expirée : rouvre cet ajout dans Atlas.".encode("utf-8"),"text/plain; charset=utf-8")
            else:self.send_data(200,doc,"text/html; charset=utf-8",POLICY)
            return
        if path.startswith("/manuel/"):
            # Captures du manuel intégré (v0.21.0).
            from .manual import IMAGES
            name=path[len("/manuel/"):]
            if re.fullmatch(r"[a-z0-9-]+\.webp",name) and (IMAGES/name).is_file():self.send_data(200,(IMAGES/name).read_bytes(),"image/webp")
            else:self.send_error(404)
            return
        if path.startswith("/voix/"):
            # Extraits des belles voix, à écouter avant de les installer (v0.22.0).
            from .speech import STATIC as VOICES
            name=path[len("/voix/"):]
            if re.fullmatch(r"[a-z0-9-]+\.mp3",name) and (VOICES/name).is_file():self.send_data(200,(VOICES/name).read_bytes(),"audio/mpeg")
            else:self.send_error(404)
            return
        if path.startswith("/vendor/"):
            # Bibliothèques livrées avec Atlas (KaTeX pour les formules) : jamais de CDN.
            types={".js":"application/javascript; charset=utf-8",".css":"text/css; charset=utf-8",".woff2":"font/woff2",".wasm":"application/wasm",".rom":"application/octet-stream"}
            root=(STATIC/"vendor").resolve();target=(STATIC/path.lstrip("/")).resolve()
            if root in target.parents and target.suffix in types and target.is_file():
                self.send_data(200,target.read_bytes(),types[target.suffix])
            else:self.send_error(404)
            return
        # Toutes les API de données exigent également le token.
        if self.headers.get("X-Local-Token") != self.state.token:
            self.json({"error":"Session non autorisée."},403); return
        query = parse_qs(urlsplit(self.path).query)
        try:
            if path == "/api/status":
                status = self.state.engine.status()
                status.update(progress=self.state.progress, data_path=str(self.state.path),studio_active=self.state.studio.active,cluster_count=len(self.state.cluster.list())+len(self.state.parc.exchange.linked()),online_models=self.state.online.choices(),evolution_active=self.state.evolution.running,evolutive_mode=self.state.evolutive.mode,uncensored=self.state.uncensored_view(status.get("models",[])))
                from . import interface
                status.update(protection=self.state.protection.alert,default_model=interface.load(self.state.path)["default_model"],paused=self.state.power.paused,extreme=self.state.power.extreme)
                self.json(status)
            elif path == "/api/noyau":
                self.json(self.state.core.view())   # appareils connectés, charge, agent et skill en cours
            elif path == "/api/neural":
                q=lambda k,d="":query.get(k,[d])[0]
                from . import interface
                self.json({**self.state.neural_live.view(int(q("after","0")),int(q("version","-1")),q("selected"),q("opened"),q("density")),"theme":interface.look(interface.load(self.state.path))})
            elif path == "/api/neural/titre":
                self.json({"titre":self.state.neural_live.title(query.get("id",[""])[0])})   # v0.78.0 : seulement quand la personne clique « Voir le titre »
            elif path == "/api/neural/find":
                self.json(self.state.neural_live.find(query.get("q",[""])[0]))
            elif path == "/api/load":
                self.json(self.state.load.read())   # charge CPU, GPU, RAM et VRAM en direct
            elif path == "/api/activity":
                self.json(self.state.activity.view(int(query.get("after",["0"])[0])))
            elif path == "/api/update":
                self.json(updater.notice())
            elif path == "/api/online":
                self.json({**self.state.online.status(),"lessons":self.state.lessons.list()})
            elif path == "/api/models/installed":
                self.json(self.state.installed.status())
            elif path == "/api/catalogue":
                self.json(self.state.catalog.status())
            elif path == "/api/rig":
                self.json({"config":rig_config(self.state.path),"status":rig_status(self.state.path)})
            elif path == "/api/vault":
                self.json(self.state.vault.status())
            elif path == "/api/resources":
                self.json({"limits":read_limits(self.state.path),"hardware":self.state.engine.refresh_hardware(),"backend":local_backend.config(self.state.path)})
            elif path == "/api/managed":
                self.json({"config":managed_config(self.state.path),"status":managed_status(self.state.path)})
            elif path == "/api/gpu":
                self.json(self.state.engine.gpu_status())
            elif path == "/api/brain":
                self.json(self.state.engine.brain_status())
            elif path == "/api/evolution":
                self.json(self.state.evolution.status())
            elif path == "/api/evolution/feedback":
                self.json(self.state.evolution.experience.rows())
            elif path == "/api/memory-training":
                # v0.10.0 : aperçu du jeu tiré de la mémoire + machines possibles (machines connectées sur demande).
                self.json({**self.state.evolution.memory_status(query.get("remote",["0"])[0]=="1"),"prepare":self.state.evolution.prepare_status()})
            elif path == "/api/evolution/log":
                self.json({"text":self.state.evolution.log(query["id"][0])})
            elif path == "/api/cluster":
                self.json(self.state.cluster.list())
            elif path == "/api/cluster/health":
                self.json(self.state.cluster.health())
            elif path == "/api/files":
                pid=query.get("project",[""])[0]
                folder=self.state.projects.folder(self.state.projects.get(int(pid))) if pid else None
                self.json(self.state.files.listing(folder))
            elif path == "/api/page":
                from .page import catalogue
                self.json(catalogue())
            elif path == "/api/downloads":
                self.json(self.state.downloads.view())
            elif path == "/api/projects":
                self.json(self.state.projects.list(archived=query.get("archived",["0"])[0]=="1"))
            elif path == "/api/project":
                self.json(self.state.projects.get(int(query["id"][0])))
            elif path == "/api/project/search":
                self.json(self.state.projects.search(int(query["id"][0]),query.get("q",[""])[0]))
            elif path == "/api/project/export":
                name,raw=self.state.projects.export(int(query["id"][0]))
                self.json({"name":name,"data":base64.b64encode(raw).decode()})
            elif path == "/api/diagnostic":
                self.json(self.state.setup.status())
            elif path == "/api/mesdonnees":
                from . import mesdonnees
                places=mesdonnees.Places(data=self.state.path)
                self.json({"exports":mesdonnees.find_exports(places),"result":mesdonnees.take_result(places)})
            elif path == "/api/storage":
                self.json(self.state.storage.view())
            elif path == "/api/storage/job":
                self.json(self.state.storage.job)
            elif path == "/api/neurolab":
                self.json(self.state.neurolab.view())
            elif path == "/api/neurolab/job":
                self.json(self.state.neurolab.job)
            elif path == "/api/pcb":
                self.json(self.state.pcb.view())
            elif path == "/api/pcb/job":
                self.json(self.state.pcb.job)
            elif path == "/api/pcb/circuit":
                self.json(self.state.pcb.get((query.get("id") or [""])[0]))
            elif path == "/api/pcb/composants":
                self.json(self.state.pcb.parts((query.get("q") or [""])[0]))
            elif path == "/api/pcb/composant":
                self.json(self.state.pcb.part((query.get("type") or [""])[0]))
            elif path == "/api/pcb/catalogue":
                self.json(self.state.pcb.shop((query.get("q") or [""])[0],(query.get("empreinte") or [""])[0][:160]))
            elif path == "/api/pcb/image":
                found=self.state.pcb.picture((query.get("id") or [""])[0],(query.get("nom") or [""])[0])
                if found:self.send_data(200,*found,policy="default-src 'none'; style-src 'unsafe-inline'")
                else:self.json({"error":"Image absente."},404)
            elif path == "/api/pcb/file":
                self.send_data(200,self.state.pcb.file((query.get("id") or [""])[0],(query.get("nom") or [""])[0]),"application/octet-stream")
            elif path == "/api/protection":
                self.json(self.state.protection.view())
            elif path == "/api/fluidity":
                self.json(self.state.fluidity.view())
            elif path == "/api/puissance":
                self.json(self.state.power.view())
            elif path == "/api/tailles":
                self.json(SIZES.view())
            elif path == "/api/reprendre":
                self.json(self.state.reprise.preview(query.get("tout",["1"])[0]=="1"))
            elif path == "/api/reprendre/etat":
                self.json(self.state.reprise.view())
            elif path == "/api/reprendre/restes":
                self.json(self.state.reprise.leftovers())
            elif path == "/api/router":
                self.json(self.state.router.view())
            elif path == "/api/interface":
                from . import interface
                self.json(interface.load(self.state.path))
            elif path == "/api/hub":
                self.json(self.state.hub.view())
            elif path == "/api/hub/search":
                self.json(self.state.hub.search(query.get("q",[""])[0],query.get("source",[""])[0],query.get("sort",[""])[0]))
            elif path == "/api/hub/repo":
                self.json(self.state.hub.repo(query.get("id",[""])[0]))
            elif path == "/api/hub/updates":
                self.json(self.state.hub.updates())
            elif path == "/api/originals":
                self.json(self.state.originals.view())
            elif path == "/api/engine/report":
                from .engine_report import report
                self.json(report(self.state.engine))
            elif path == "/api/diagnostic/plan":
                self.json(self.state.setup.plan())
            elif path == "/api/manual":
                from .manual import manual
                self.json(manual().data())   # v0.21.0 : fiches écrites à l'avance, aucun modèle
            elif path == "/api/manual/search":
                from .manual import manual
                self.json(manual().answer(query.get("q",[""])[0]))
            elif path == "/api/manual/live":
                from .manual import live
                self.json(live(self.state,self.server.server_port))
            elif path == "/api/guide":
                self.json(self.state.guide.status())
            elif path == "/api/lab":
                self.json(self.state.lab.status())
            elif path == "/api/erreurs":
                self.json(self.state.mistakes.status())
            elif path == "/api/tableau":
                self.json(self.state.tableau.status())
            elif path == "/api/exam":
                self.json(self.state.exam.status())
            elif path == "/api/teacher":
                self.json(self.state.teacher.status())
            elif path == "/api/explorer":
                self.json(self.state.explorer.status())
            elif path == "/api/sites":
                self.json(self.state.sites.status())
            elif path == "/api/learning":
                self.json({**self.state.learner.status(),"study":self.state.topics.status()})
            elif path == "/api/studio/jobs":
                self.json(self.state.studio.list())
            elif path == "/api/studio/job":
                self.json(self.state.studio.get(query["id"][0]))
            elif path == "/api/studio/file":
                self.json({"text":self.state.studio.file(query["id"][0],query["name"][0])})
            elif path == "/api/studio/export":
                self.json({"base64":self.state.studio.export(query["id"][0])})
            elif path == "/api/studio/runtimes":
                self.json({k:{**{a:v[a] for a in ("label","image")},"libraries":k in DEPS} for k,v in RUNTIMES.items()})
            elif path == "/api/packages":
                self.json(self.state.studio.packages.status())
            elif path == "/api/studio/diagnostic":
                runtime=query.get("runtime",[""])[0]
                if runtime and runtime not in RUNTIMES:raise ValueError("Runtime invalide.")
                self.json(prepare_status(runtime or None))
            elif path == "/api/skills":
                self.json(self.state.skill_select.with_record(self.state.skills.list(query.get("kind",["skill"])[0],query.get("q",[""])[0],
                    query.get("filter",["all"])[0],int(query.get("offset",["0"])[0]),int(query.get("limit",["50"])[0]),query.get("avis",[""])[0])))
            elif path == "/api/relecture/notes":
                self.json({**self.state.reviewer.notes.list(offset=int(query.get("offset",["0"])[0]),**{k:query.get(k,[""])[0] for k in ("q","kind","etat","avis")}),"undo":len(self.state.reviewer.undo.get("ids") or [])})
            elif path == "/api/skills/relecture":
                self.json(self.state.reviewer.status())
            elif path == "/api/suivi":
                self.json({"relecture":self.state.reviewer.status(),"index":self.state.sense.progress()})
            elif path == "/api/suivi/controle":
                from .protection import before
                text=before(self.state.path,query.get("quoi",["relecture"])[0])
                if text:self.state.activity.say("memoire",text,repeat=60)
                self.json({"texte":text})
            elif path == "/api/sens":
                self.json(self.state.sense.status())
            elif path == "/api/sens/mot":
                self.json({"liens":self.state.sense.related(query.get("mot",[""])[0])})
            elif path == "/api/sens/essai":
                self.json(rappel.trial(self.state.memory,query.get("q",[""])[0][:500]))
            elif path == "/api/skills/item":
                self.json(self.state.skills.get(query["id"][0]))
            elif path == "/api/skills/import":
                self.json(self.state.skill_import.status())
            elif path == "/api/skills/select/config":
                self.json(self.state.skill_select.config)
            elif path == "/api/skills/index":
                self.json(self.state.skill_select.index_status())
            elif path == "/api/skills/evolution":
                self.json(self.state.evolver.status())
            elif path == "/api/skills/versions":
                self.json(self.state.evolver.versions_of(query["kind"][0],query["name"][0]))
            elif path=="/api/skills/variants":
                self.json(self.state.evolver.variants_of(query["name"][0]))
            elif path == "/api/skills/tests":
                self.json(self.state.evolver.read_tests(query["kind"][0],query["name"][0]))
            elif path.startswith("/api/evo/"):
                evo=self.state.evolutive;name=path[len("/api/evo/"):]
                views={"status":evo.status,"acee":evo.view_acee,"dnge":evo.view_dnge,"anre":evo.view_anre,"guardian":evo.view_guardian,
                       "events":evo.events}
                if name=="report":self.json(evo.view_report((query.get("day") or [None])[0]))
                elif name=="progres":
                    from .progres import view as progress_view
                    self.json(progress_view(self.state))
                elif name in views:
                    if name=="anre":evo.ensure_proposals()
                    self.json(views[name]())
                else:self.json({"error":"Adresse inconnue."},404)
            elif path == "/api/chats":
                self.json(self.state.memory.list_chats())
            elif path == "/api/messages":
                self.json(self.state.memory.messages(int(query["id"][0])))
            elif path == "/api/personal":
                from .personal import STYLES
                self.json({"facts":self.state.personal.list(),"settings":self.state.personal.settings(),
                           "styles":[{"id":k,"label":v[0]} for k,v in STYLES.items()]+[{"id":"perso","label":"Personnalisé"}]})
            elif path == "/api/direction":
                self.json(self.state.direction_view())
            elif path == "/api/voice":
                from . import voice
                self.json(voice.status(self.state.engine.hw.get("ram",0)))
            elif path == "/api/speech":
                self.json(self.state.speech.status())
            elif path == "/api/chats/search":
                self.json(self.state.memory.search_messages((query.get("q") or [""])[0]))
            elif path == "/api/chat/partial":
                eng=self.state.engine
                busy=self.state.chat_lock.locked()
                ap=self.state.approval
                self.json({"text":getattr(eng,"partial","") if busy and not getattr(eng,"partial_hidden",False) else "","thinking":getattr(eng,"partial_thinking","") if busy else "","progress":self.state.progress,
                           "approval":{k:ap[k] for k in ("id","label","tool","arguments","once")} if ap else None})
            elif path == "/api/connectors":
                self.json(self.state.connectors.status())
            elif path.startswith("/api/plus/"):
                r=self.state.plus.get(path[len("/api/plus/"):],{k:v[0] for k,v in query.items()})
                self.json({"error":"Adresse inconnue."} if r is None else r,404 if r is None else 200)
            elif path == "/api/parc" or path.startswith("/api/parc/"):
                self.json(self.state.parc.get(path[len("/api/parc"):].strip("/"),{k:v[0] for k,v in query.items()}))
            elif path == "/api/creations" or path.startswith("/api/creations/"):
                self.json(self.state.briques.get(path[len("/api/creations"):].strip("/"),{k:v[0] for k,v in query.items()}))
            elif path == "/api/fiches" or path.startswith("/api/fiches/"):
                self.json(self.state.fiches.ask(path[len("/api/fiches"):].strip("/"),{k:v[0] for k,v in query.items()}))
            elif path == "/api/notes":
                came=self.state.parc.exchange.origins()     # v0.75.0 : PC d'où vient chaque texte
                self.json([{**n,"de":came[n["id"]]} if n["id"] in came else n for n in self.state.memory.list_notes()])
            elif path == "/api/note":
                result = self.state.memory.get_note(int(query["id"][0]))
                self.json(result if result else {"error":"Note introuvable."}, 200 if result else 404)
            else:
                self.json({"error":"Adresse inconnue."},404)
        except (KeyError, ValueError, OSError, RuntimeError) as exc:
            self.json({"error":str(exc)},400)
        except Exception as exc:
            self.state.journaux.crash(exc,"Page "+path)
            raise

    def do_POST(self):
        if not self.authorized(True):
            return
        try:
            if self.headers.get("Content-Type","").split(";")[0] != "application/json":
                raise ValueError("Format JSON obligatoire.")
            length = int(self.headers.get("Content-Length","0"))
            path = urlsplit(self.path).path
            if not 0 < length <= (telechargement.MAX_BODY if path == "/api/downloads/save" else MAX_BODY):
                raise ValueError("Requête trop grande ou vide.")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data,dict):
                raise ValueError("Objet JSON attendu.")
            m = self.state.memory
            if path == "/api/chats/new":
                self.json({"id":m.new_brief() if data.get("brief") is True else m.new_chat()})
            elif path.startswith("/api/plus/"):
                r=self.state.plus.post(path[len("/api/plus/"):],data)
                self.json({"error":"Adresse inconnue."} if r is None else r,404 if r is None else 200)
            elif path.startswith("/api/fiches/"):
                self.json(self.state.fiches.post(path[len("/api/fiches/"):],data))
            elif path.startswith("/api/creations/"):
                self.json(self.state.briques.post(path[len("/api/creations/"):],data))
            elif path.startswith("/api/parc/"):
                action=path[len("/api/parc/"):];mine=action=="appareil" and data.get("id")=="pc"
                if mine:self.state.power.guard("parc",data.get("limits") or {})
                r=self.state.parc.post(action,data)
                if mine:self.state.power.took("parc")
                self.json(r)
            elif path == "/api/activity/config":
                self.state.activity.configure(data); self.json(self.state.activity.view())
            elif path == "/api/pouls":
                self.json(self.state.pulse.beat(data))
            elif path == "/api/neural/window":
                self.json(self.state.neural_window.open(self.server.server_port))
            elif path == "/api/activity/window":
                self.state.activity.open_window(); self.json(self.state.activity.view())
            elif path == "/api/update/seen":
                updater.mark_seen(); self.json({"ok":True})
            elif path == "/api/chats/delete":
                m.delete_chat(int(data["id"])); self.json({"ok":True})
            elif path.startswith("/api/direction/"):
                from .direction import AUTONOMY,compare
                dr=self.state.direction;act=path[len("/api/direction/"):]
                if act in ("save","restore"):
                    new=dr.save(data) if act=="save" else dr.restore(data["id"])
                    self.state.evolver.configure({"level":AUTONOMY[new["autonomy"]]})
                    self.json(self.state.direction_view())
                elif act=="test":
                    if not self.state.share.claim():raise ValueError("Le moteur est occupé : réessaie après la réponse en cours.")
                    try:
                        name,_,_,_=self.state.engine.resolve(local_only(str(data.get("model","auto"))))
                        self.json(compare(self.state.engine,name,data.get("question",""),data.get("direction") or dr.get()))
                    finally:self.state.chat_lock.release()
                else:raise ValueError("Action inconnue.")
            elif path.startswith("/api/personal/"):
                pm=self.state.personal;act=path[len("/api/personal/"):]
                if act=="add":self.json({"id":pm.add(str(data.get("text","")))})
                elif act=="update":pm.update(int(data["id"]),str(data.get("text","")));self.json({"ok":True})
                elif act=="delete":self.json({"deleted":pm.delete(data.get("id"),data.get("all") is True)})
                elif act=="config":self.json(pm.configure(data))
                elif act=="learn":
                    if not self.state.share.claim():raise ValueError("Le moteur est occupé : réessaie après la réponse en cours.")
                    try:
                        name,_,_,_=self.state.engine.resolve(local_only(str(data.get("model","auto"))))
                        self.json({"added":pm.learn(self.state.engine,name)})
                    finally:self.state.chat_lock.release()
                else:self.json({"error":"Adresse inconnue."},404)
            elif path == "/api/online/config":
                self.json(self.state.online.configure(data))
            elif path == "/api/online/key":
                self.json(self.state.online.set_key(str(data.get("provider","")),data.get("key",""),data.get("account","")))
            elif path == "/api/online/activate":
                self.json(self.state.online.activate(str(data.get("provider","")),data.get("on") is True))
            elif path == "/api/online/test":
                tested=self.state.online.test(str(data.get("provider","")))
                self.state.guide.online_works();self.json(tested)
            elif path == "/api/online/lessons/delete":
                self.json({"deleted":self.state.lessons.delete(data.get("id"),data.get("all") is True)})
            elif path == "/api/voice/transcribe":
                # v0.9.5 : dictée transcrite sur ce PC (faster-whisper), l'audio n'est pas gardé.
                from . import voice
                try:raw=base64.b64decode(str(data.get("data","")),validate=True)
                except ValueError:raise ValueError("Enregistrement mal transmis.")
                ext="."+str(data.get("ext","webm")).lower().lstrip(".")[:5]
                self.json(voice.transcribe(raw,ext,self.state.engine.hw.get("ram",0),data.get("language") or None,data_dir=self.state.path))
            elif path.startswith("/api/speech/"):
                sp=self.state.speech;act=path[len("/api/speech/"):]
                if act=="say":self.send_data(200,sp.say(data.get("text",""),data.get("voice")),"audio/wav")
                elif act=="install":self.json(sp.install(str(data.get("engine","")),data.get("confirm") is True))
                elif act=="cancel":self.json(sp.cancel())
                elif act=="remove":self.json(sp.remove())
                elif act=="config":self.json(sp.configure(data))
                elif act=="record":
                    try:raw=base64.b64decode(str(data.get("data","")),validate=True)
                    except ValueError:raise ValueError("Enregistrement mal transmis.")
                    self.json(sp.record(raw,data.get("consent"),data.get("fidelity"),data.get("reference_text")))
                elif act=="reference":self.json(sp.reference(data.get("fidelity"),data.get("reference_text")))
                elif act=="original":self.send_data(200,sp.original(),"audio/wav")
                elif act=="forget":self.json(sp.forget())
                else:self.json({"error":"Adresse inconnue."},404)
            elif path == "/api/chat/approve":
                ap=self.state.approval
                if not ap or ap["id"]!=str(data.get("id","")):raise ValueError("Cette demande d'accord a expiré.")
                ap["allow"]=data.get("allow") is True;ap["always"]=data.get("always") is True;ap["event"].set()
                self.json({"ok":True})
            elif path.startswith("/api/connectors/"):
                cn=self.state.connectors;act=path[len("/api/connectors/"):]
                if act=="add":self.json(cn.add(data))
                elif act=="update":self.json(cn.update(str(data.get("id","")),data))
                elif act=="delete":cn.delete(str(data.get("id","")));self.json({"ok":True})
                elif act=="test":
                    from .mcp import MCPError
                    try:self.json(cn.test(str(data.get("id",""))))
                    except MCPError as exc:raise ValueError(str(exc))
                else:self.json({"error":"Adresse inconnue."},404)
            elif path.startswith("/api/page/"):
                from . import page
                self.json(page.post(self.state,path[len("/api/page/"):],data))
            elif path == "/api/artifacts":
                aid=self.state.artifacts.add(data.get("kind",""),data.get("content",""),data.get("title",""),self.server.server_port)
                self.json({"id":aid,"url":"/artifact/"+aid})
            elif path == "/api/chats/truncate":
                if self.state.chat_lock.locked():raise ValueError("Attends la fin de la réponse en cours (ou arrête-la).")
                self.json({"deleted":m.truncate(int(data["chat"]),int(data["message"]))})
            elif path == "/api/chat/stop":
                ev=getattr(self.state.engine,"cancel_event",None)
                if ev is not None and self.state.chat_lock.locked():ev.set()
                self.json({"ok":True,"stopping":self.state.chat_lock.locked()})
            elif path == "/api/notes/add":
                self.json({"id":m.add_note(str(data["title"]),str(data["text"]),str(data.get("kind","note"))[:30])})
            elif path == "/api/notes/import":
                raw,done=self.state.deposits.read(data,"memoire")
                name,text = decode_file(data,raw);done()
                if data.get("path"):
                    nid,result = m.import_document(str(data["path"])[:2000],text); self.json({"id":nid,"result":result})
                else:self.json({"id":m.add_note(name,text,"document")})
            elif path == "/api/notes/update":
                m.update_note(int(data["id"]),str(data["title"]),str(data["text"])); self.json({"ok":True})
            elif path == "/api/notes/delete":
                m.delete_note(int(data["id"])); self.json({"ok":True})
            elif path == "/api/engine/start":
                self.state.engine.start(); self.json({"ok":True})
            elif path == "/api/hub/install":
                if self.state.evolution.running:raise ValueError("Entraînement en cours.")
                self.json(self.state.hub.install(str(data.get("name","")),data.get("confirm"),data.get("free") is True))
            elif path == "/api/hub/update":
                if self.state.evolution.running:raise ValueError("Entraînement en cours.")
                self.state.hub.update(str(data.get("name","")),data.get("confirm")); self.json({"ok":True})
            elif path == "/api/hub/check":
                self.state.hub.start_check(); self.json({"ok":True})
            elif path == "/api/hub/ignore":
                self.state.hub.ignore(data.get("key","")); self.json(self.state.hub.updates())
            elif path == "/api/hub/daily":
                self.state.hub.save(daily=data.get("on") is True); self.json({"ok":True})
            elif path == "/api/hub/mode":
                self.state.hub.set_mode(str(data.get("mode",""))); self.json(self.state.hub.view())
            elif path == "/api/hub/free":
                self.state.hub.use_free(str(data.get("name",""))); self.json({"ok":True})
            elif path == "/api/hub/source":
                hub=self.state.hub
                if data.get("action")=="add":hub.add_source(data.get("value"),data.get("free") is True)
                elif data.get("action")=="remove":hub.remove_source(str(data.get("id","")))
                else:hub.show_source(str(data.get("id","")),data.get("on") is True)
                self.json({"sources":hub.sources()})
            elif path == "/api/storage/move":
                self.state.storage.move(data.get("folder"),data.get("confirm"));self.json({"ok":True})
            elif path == "/api/storage/cancel":
                self.state.storage.cancel();self.json({"ok":True})
            elif path == "/api/storage/erase-old":
                self.json(self.state.storage.erase_old(data.get("confirm")))
            elif path == "/api/storage/fast":
                self.state.storage.fast(str(data.get("name","")),data.get("on"));self.json({"ok":True})
            elif path == "/api/pcb/create":
                self.json(self.state.pcb.create(data))
            elif path == "/api/pcb/model":
                self.json(self.state.pcb.from_model(str(data.get("modele",""))))
            elif path == "/api/pcb/save":
                self.json(self.state.pcb.save(data))
            elif path == "/api/pcb/change":
                self.json(self.state.pcb.change(str(data.get("id","")),data.get("texte")))
            elif path == "/api/pcb/simulate":
                self.json(self.state.pcb.simulate(str(data.get("id","")),data.get("reglages")))
            elif path == "/api/pcb/build":
                self.json(self.state.pcb.build(str(data.get("id","")),data.get("trous") is not False))
            elif path in ("/api/pcb/continue","/api/pcb/undo"):
                self.json(getattr(self.state.pcb,"resume" if path.endswith("continue") else "undo")(str(data.get("id",""))))
            elif path == "/api/pcb/install":
                if data.get("confirm") is not True:raise ValueError("Confirme l'installation de KiCad.")
                self.json(self.state.pcb.install(str(data.get("then") or "")))
            elif path == "/api/pcb/arduino_install":
                if data.get("confirm") is not True: raise ValueError("Confirme d'abord.")
                self.json(self.state.pcb.install_arduino(str(data.get("famille") or "avr")))
            elif path == "/api/pcb/code":
                self.json(self.state.pcb.save_code(str(data.get("id","")),str(data.get("ref","")),data.get("code")))
            elif path == "/api/pcb/code_ia":
                self.json(self.state.pcb.write_code(str(data.get("id","")),str(data.get("ref","")),data.get("texte")))
            elif path == "/api/pcb/compile":
                self.json(self.state.pcb.compile_code(str(data.get("id","")),str(data.get("ref",""))))
            elif path == "/api/pcb/trial":
                self.json(self.state.pcb.trial(str(data.get("id","")),data))
            elif path == "/api/pcb/buy":
                self.json(self.state.pcb.buy(str(data.get("id","")),data.get("choix")))
            elif path == "/api/pcb/propose":
                self.json(self.state.pcb.propose(str(data.get("id",""))))
            elif path in ("/api/pcb/catalogue_install","/api/pcb/catalogue_delete"):
                if data.get("confirm") is not True: raise ValueError("Confirme d'abord.")
                self.json(self.state.pcb.install_catalogue() if path.endswith("install") else self.state.pcb.delete_catalogue())
            elif path == "/api/pcb/cancel":
                self.state.pcb.halt();self.json({"ok":True})
            elif path in ("/api/pcb/agree","/api/pcb/delete"):
                self.json(getattr(self.state.pcb,path.rsplit("/",1)[1])(str(data.get("id","")),data.get("confirm")))
            elif path in ("/api/pcb/export","/api/pcb/open_kicad"):
                self.json(getattr(self.state.pcb,path.rsplit("/",1)[1])(str(data.get("id",""))))
            elif path == "/api/neurolab/start":
                self.json(self.state.neurolab.start(data))
            elif path == "/api/neurolab/cancel":
                self.state.neurolab.halt();self.json({"ok":True})
            elif path == "/api/neurolab/restore":
                self.json(self.state.neurolab.restore())
            elif path == "/api/neurolab/tidy":
                self.json(self.state.neurolab.tidy(data.get("confirm")))
            elif path == "/api/neurolab/detail":
                self.json(self.state.neurolab.detail(str(data.get("id",""))))
            elif path == "/api/neurolab/recheck":
                self.json(self.state.neurolab.recheck(str(data.get("id",""))))
            elif path in ("/api/neurolab/adopt","/api/neurolab/delete"):
                self.json(getattr(self.state.neurolab,path.rsplit("/",1)[1])(str(data.get("id","")),data.get("confirm")))
            elif path == "/api/protection":
                self.json(self.state.protection.configure(data))
            elif path == "/api/fluidity":
                self.json(self.state.fluidity.configure(data))
            elif path == "/api/puissance":
                self.json(self.state.power.configure(data))
            elif path == "/api/router":
                self.json(self.state.router.configure(data))
            elif path == "/api/router/try":
                r=self.state.router.route(str(data.get("text",""))[:5000])
                self.json({**r,"model":self.state.engine.resolve(r["model"])[0]})
            elif path == "/api/interface":
                from . import interface
                self.json(interface.save(self.state.path,{k:data[k] for k in ("theme","expert","neural") if k in data}))
            elif path == "/api/stop-all":
                from .arret import stop_all
                self.json(stop_all(self.state))
            elif path == "/api/resume-all":
                from .arret import resume_all
                self.json(resume_all(self.state))
            elif path == "/api/models/default":
                self.json(self.state.installed.set_default(str(data.get("name",""))))
            elif path == "/api/models/load":
                self.json(self.state.installed.load(str(data.get("name",""))))
            elif path == "/api/models/unload":
                self.json(self.state.installed.unload(str(data.get("name",""))))
            elif path == "/api/models/ask":
                self.json(self.state.installed.ask(str(data.get("name","")),data.get("question")))
            elif path == "/api/llama/add":
                self.json({"name":self.state.llama.add(data.get("path"))})
            elif path == "/api/llama/forget":
                self.state.llama.forget(str(data.get("name",""))); self.json({"ok":True})
            elif path == "/api/originals/config":
                self.state.originals.configure(data.get("folder"),data.get("auto")); self.json(self.state.originals.view())
            elif path == "/api/originals/keep":
                self.state.originals.keep(str(data.get("name",""))); self.json({"ok":True})
            elif path == "/api/engine/cancel":
                self.state.engine.cancel_download(); self.json({"ok":True})
            elif path == "/api/engine/resume":
                if self.state.evolution.running:raise ValueError("Entraînement en cours.")
                self.json({"name":self.state.engine.resume_download()})
            elif path == "/api/models/test":
                self.json(self.state.installed.test(str(data.get("name",""))))
            elif path == "/api/catalogue/install":
                if self.state.evolution.running:raise ValueError("Entraînement en cours.")
                self.json(self.state.catalog.install(data))
            elif path == "/api/models/delete":
                self.json(self.state.installed.delete(data))
            elif path == "/api/catalogue/stop":
                self.state.catalog.close();self.json({"ok":True})
            elif path == "/api/rig/config":
                self.json(save_rig(self.state.path,data))
            elif path == "/api/engine/pull":
                if self.state.evolution.running:raise ValueError("Entraînement en cours.")
                self.state.engine.pull(str(data["model"])); self.json({"ok":True})
            elif path == "/api/uncensored/install":
                if data.get("confirm") is not True:raise ValueError("Autorise explicitement le téléchargement.")
                if self.state.evolution.running:raise ValueError("Entraînement en cours.")
                self.json(self.state.install_uncensored())
            elif path == "/api/vision/install":
                if data.get("confirm") is not True:raise ValueError("Autorise explicitement le téléchargement.")
                if self.state.evolution.running:raise ValueError("Entraînement en cours.")
                self.json(self.state.install_model(self.state.vision_offer()))
            elif path == "/api/brain/install":
                if self.state.evolution.running:raise ValueError("Entraînement en cours.")
                self.json({"variant":self.state.engine.install_atlas(str(data.get("base","auto")),force=data.get("force") is True)})
            elif path == "/api/vault/config":
                self.json(self.state.vault.configure(data))
            elif path == "/api/vault/run":
                self.json(self.state.vault.trigger())
            elif path == "/api/vault/cancel":
                self.json(self.state.vault.interrupt())
            elif path == "/api/backend/config":
                self.json(local_backend.configure(self.state.path,data))
            elif path == "/api/backend/test":
                self.json(local_backend.status(self.state.path))
            elif path == "/api/strata/update":
                if self.state.chat_lock.locked():raise ValueError("Attends la fin de la discussion.")
                self.json(self.state.strata_maintenance.start(data.get("folder"), data.get("confirm")))
            elif path == "/api/strata/update/status":
                self.json(self.state.strata_maintenance.view())
            elif path == "/api/resources/config":
                self.state.power.guard("cluster",data)
                saved=save_limits(self.state.path,data);self.state.power.took("cluster");self.json(saved)
            elif path == "/api/managed/config":
                self.json(save_managed(self.state.path,data))
            elif path == "/api/evolution/config":
                self.json(self.state.evolution.configure(data))
            elif path == "/api/evolution/feedback/add":
                r=self.state.evolution.add_feedback(data["question"],data["answer"])
                self.state.plus.learn_subject(str(data["question"]),self.state.router.route(str(data["question"]))["domain"])   # une réponse approuvée confirme le sujet
                self.state.mistakes.adopt()
                self.json(r)
            elif path == "/api/evolution/feedback/delete":
                self.state.evolution.experience.delete(data["key"]);self.json({"ok":True})
            elif path == "/api/evolution/run":
                self.json({"id":self.state.evolution.start()})
            elif path == "/api/evolution/cancel":
                self.state.evolution.cancel();self.json({"ok":True})
            elif path == "/api/evolution/try":
                self.json(self.state.evolution.try_version(data.get("id")))
            elif path == "/api/evolution/activate":
                self.json(self.state.evolution.activate(data.get("id")))
            elif path == "/api/evolution/probe":
                self.json(self.state.evolution.probe())
            elif path == "/api/memory-training/config":
                self.json(self.state.evolution.memory_configure(data))
            elif path == "/api/memory-training/run":
                self.json(self.state.evolution.start_memory(str(data.get("target","")) or None))
            elif path == "/api/memory-training/prepare":
                self.json(self.state.evolution.prepare(str(data.get("base","mini"))))
            elif path == "/api/engine/benchmark":
                if not self.state.share.claim():
                    self.json({"error":"Atlas est occupé."},409);return
                try:
                    self.state.progress="Benchmark local en cours…"
                    self.json(self.state.engine.benchmark(local_only(str(data.get("model","auto")))))
                finally:
                    self.state.progress="";self.state.chat_lock.release()
            elif path == "/api/gpu/config":
                # v0.9.9 : choix de la carte graphique ; le moteur Ollama redémarre pour l'appliquer.
                if self.state.evolution.running:raise ValueError("Entraînement en cours.")
                self.json(self.state.engine.configure_gpu(data))
            elif path == "/api/engine/hardware":
                self.json(self.state.engine.refresh_hardware(force=True))
            elif path == "/api/cluster/add":
                self.json(self.state.cluster.add(data))
            elif path == "/api/cluster/enable":
                self.state.cluster.enable(str(data["key"]),data.get("on") is True);self.json({"ok":True})
            elif path == "/api/cluster/delete":
                self.state.cluster.delete(str(data["key"]));self.json({"ok":True})
            elif path == "/api/guide":
                self.json(self.state.guide.update(data))
            elif path == "/api/guide/online":
                self.json(self.state.guide.try_online())
            elif path == "/api/guide/objective":
                self.json(self.state.guide.add_objective(data.get("text","")))
            elif path.startswith("/api/lab/"):
                la=self.state.lab;act=path[len("/api/lab/"):]
                if act=="target/add":self.json(la.add_target(data.get("kind"),data.get("address",""),data.get("name",""),data.get("mine")))
                elif act=="target/delete":self.json(la.delete_target(data["id"]))
                elif act=="target/check":self.json(la.check_target(data.get("id",0)))
                elif act=="code":self.json(la.check_code(data.get("folder","")))
                elif act=="file":self.json(la.check_file(data.get("name",""),data.get("data","")))
                elif act=="explain":self.json(la.explain(data["id"],data.get("index")))
                elif act=="report/delete":self.json(la.delete_report(data["id"]))
                elif act=="stop":la.halt();self.json(la.status())
                elif act=="play":self.json(la.play(data.get("id"),str(data.get("text",""))))
                elif act=="hint":self.json(la.hint(data.get("id"),data.get("number",0)))
                elif act=="answer":self.json(la.answer(data.get("id"),data.get("text","")))
                elif act=="reveal":self.json(la.reveal(data.get("id")))
                elif act=="train":self.json(la.train())
                else:raise ValueError("Action inconnue.")
            elif path.startswith("/api/erreurs/"):
                r=self.state.mistakes.post(path[len("/api/erreurs/"):],data)
                self.json({"error":"Adresse inconnue."} if r is None else r,404 if r is None else 200)
            elif path.startswith("/api/tableau/"):
                ta=self.state.tableau;act=path[len("/api/tableau/"):]
                ta.port=self.server.server_port
                if act=="config":self.json(ta.configure(data))
                elif act=="start":
                    who=data.get("who")
                    if not isinstance(who,list) or len(who)>50:raise ValueError("Choisis au moins une IA.")
                    self.json(ta.start(who))
                elif act=="stop":ta.halt();self.json(ta.status())
                elif act=="paste":self.json(ta.paste(data.get("name",""),data.get("text","")))
                elif act=="detail":self.json(ta.detail(data["id"]))
                elif act=="delete":self.json(ta.delete(data["id"]))
                else:raise ValueError("Action inconnue.")
            elif path.startswith("/api/exam/"):
                ex=self.state.exam;act=path[len("/api/exam/"):]
                if act=="config":self.json(ex.configure(data))
                elif act=="start":self.json(ex.start())
                elif act=="stop":ex.halt();self.json(ex.status())
                elif act=="add":self.json(ex.add(data.get("question",""),data.get("answer",""),data.get("topic","")))
                elif act=="delete":self.json(ex.delete(data["id"]))
                else:raise ValueError("Action inconnue.")
            elif path.startswith("/api/teacher/"):
                te=self.state.teacher;act=path[len("/api/teacher/"):]
                if act=="config":self.json(te.configure(data))
                elif act=="start":self.json(te.start(str(data.get("topic","")).strip()))
                elif act=="stop":te.halt();self.json(te.status())
                elif act=="decide":self.json(te.decide(data["id"],data.get("choice"),data.get("text","")))
                elif act=="clear":self.json(te.clear())
                else:raise ValueError("Action inconnue.")
            elif path.startswith("/api/sites/"):
                si=self.state.sites;act=path[len("/api/sites/"):]
                if act=="add":self.json(si.add(str(data.get("url","")),str(data.get("goal","")),data.get("part") is True))
                elif act=="resume":self.json(si.resume(data["id"]))
                elif act=="pause":self.json(si.pause(data["id"]))
                elif act=="conclude":self.json(si.conclude(data["id"]))
                elif act=="forget":self.json(si.forget(data["id"]))
                elif act=="sheets":self.json(si.sheets(data["id"]))
                elif act=="config":self.json(si.configure(data))
                else:raise ValueError("Action inconnue.")
            elif path.startswith("/api/explorer/"):
                ex=self.state.explorer;act=path[len("/api/explorer/"):]
                if act=="config":self.json(ex.configure(data))
                elif act=="start":self.json(ex.start(str(data.get("topic","")).strip()))
                elif act=="answer":self.json(ex.answer(data["id"],data.get("accept") is True))
                elif act=="stop":ex.halt();self.json(ex.status())
                elif act=="clear":ex.clear();self.json(ex.status())
                else:raise ValueError("Action inconnue.")
            elif path == "/api/learning/stop":
                self.state.learner.cancel_cycle.set();self.state.topics.halt();self.json(self.state.topics.status())
            elif path == "/api/learning/sheets":
                self.json(self.state.topics.sheets(data["id"]))
            elif path == "/api/learning/forget":
                self.json(self.state.topics.forget(data["id"]))
            elif path == "/api/learning/config":
                self.json(self.state.learner.configure(data))
            elif path == "/api/run":
                from .sandbox import run_snippet,SandboxError
                if not self.state.run_lock.acquire(blocking=False):
                    self.json({"error":"Un programme est déjà en cours d'exécution."},409);return
                try:
                    self.json(run_snippet(str(data.get("language","")),str(data.get("code","")),hw=self.state.engine.refresh_hardware(),
                                          timeout=min(180,max(10,int(data.get("timeout",60))))))
                except SandboxError as exc:
                    msg=str(exc);self.json({"error":msg,"need_image":"absente" in msg,"need_docker":"Docker" in msg and "absente" not in msg},400)
                finally:self.state.run_lock.release()
            elif path == "/api/run/prepare":
                from .sandbox import pull_image,SandboxError
                try:
                    done=pull_image(str(data.get("language","")))
                    if done.get("new"):
                        from .setup_auto import record_installed
                        record_installed(self.state.path,"images",item=done["image"])
                    self.json(done)
                except SandboxError as exc:self.json({"error":str(exc)},400)
            elif path == "/api/downloads/save":
                self.json(self.state.downloads.save(data))
            elif path == "/api/downloads/config":
                self.json(self.state.downloads.configure(data))
            elif path == "/api/downloads/open":
                self.json(self.state.downloads.reveal(data.get("folder")))
            elif path == "/api/files/upload":
                raw,done=self.state.deposits.read(data,"fichier")
                self.json(self.state.files.upload(str(data.get("name","")),"",str(data.get("password") or "") or None,raw=raw));done()
            elif path == "/api/files/part":
                self.json(self.state.deposits.step(data))     # v0.88.0 : un gros fichier, morceau par morceau
            elif path == "/api/tailles":
                self.json(SIZES.configure(data))
            elif path == "/api/files/folder":
                self.json(self.state.folders.step(data))      # v0.72.0 : un dossier entier, par petits lots
            elif path == "/api/files/preview":
                self.json(self.file_preview(data))
            elif path == "/api/files/create":
                folder=self.project_folder(data)
                self.json(self.state.files.create(str(data.get("name","")),str(data.get("content","")),save=data.get("save") is True,folder=folder))
            elif path == "/api/files/archive":
                self.json(self.state.files.archive(str(data.get("name","")),data.get("files"),save=data.get("save") is True,folder=self.project_folder(data),base=str(data.get("base") or "") or None))
            elif path == "/api/files/open":
                self.json(self.state.files.open_workspace(str(data.get("name","")),self.project_folder(data),str(data.get("password") or "") or None))
            elif path.startswith("/api/projects/"):
                self.json(self.project_post(path[len("/api/projects/"):],data))
            elif path == "/api/learning/test":
                self.json(self.state.learner.test(data))
            elif path == "/api/mesdonnees/reprendre":
                if data.get("confirm") is not True:raise ValueError("Confirme la reprise.")
                from . import mesdonnees
                self.json(mesdonnees.plan_restore(mesdonnees.Places(data=self.state.path),str(data.get("folder",""))))
            elif path == "/api/diagnostic/run":
                self.state.setup.diagnose();self.json(self.state.setup.status())
            elif path == "/api/diagnostic/install-all":
                ids=data.get("ids")
                if not isinstance(ids,list):raise ValueError("Liste d'étapes attendue.")
                if data.get("confirm") is not True:raise ValueError("Autorise explicitement l'installation.")
                if "model" in ids and self.state.evolution.running:raise ValueError("Entraînement en cours.")
                self.json(self.state.setup.install_all([str(i) for i in ids]))
            elif path == "/api/diagnostic/reboot":
                # Redémarrage demandé par la personne (bouton « Redémarrer maintenant »), annulable pendant une minute.
                if data.get("confirm") is not True:raise ValueError("Confirme le redémarrage.")
                from .windows_setup import reboot
                self.json({"ok":reboot(cancel=data.get("cancel") is True)})
            elif path == "/api/diagnostic/repair":
                ids=data.get("ids") or []
                if not isinstance(ids,list):raise ValueError("Liste de réparations attendue.")
                self.json(self.state.setup.repair([str(i) for i in ids]))
            elif path == "/api/learning/run":
                self.json(self.state.learner.trigger())
            elif path == "/api/skills/toggle":
                self.json(self.state.skills.set_enabled(str(data["id"]),data.get("enabled") is True))
            elif path == "/api/skills/save":
                self.json(self.state.skills.save(data,overwrite=data.get("overwrite") is True))
            elif path == "/api/skills/copy":
                self.json(self.state.skills.copy(str(data["id"]),data.get("name")))
            elif path == "/api/skills/delete":
                self.json(self.state.skills.delete(str(data["id"])))
            elif path == "/api/skills/reload":
                self.json({"total":self.state.skills.reload()})
            elif path == "/api/skills/select/config":
                self.json(self.state.skill_select.configure(data))
            elif path == "/api/skills/evolution/config":
                self.json(self.state.evolver.configure(data))
            elif path == "/api/skills/evolution/create":
                self.json(self.state.evolver.create_from_request(data.get("request","")))
            elif path == "/api/skills/evolution/from_chat":
                self.json(self.state.evolver.create_from_chat(m,data["chat"]))
            elif path == "/api/skills/evolution/accept":
                self.json(self.state.evolver.accept(str(data["name"])))
            elif path == "/api/skills/evolution/reject":
                self.json(self.state.evolver.reject(str(data["name"])))
            elif path == "/api/skills/evolution/improve":
                self.json(self.state.evolver.improve(str(data["id"])))
            elif path == "/api/skills/evolution/restore":
                self.json(self.state.evolver.restore(str(data["kind"]),str(data["name"]),str(data["version"])))
            elif path=="/api/skills/evolution/variant":
                self.json(self.state.evolver.use_variant(str(data["name"]),str(data["id"])))
            elif path == "/api/skills/tests/save":
                self.json(self.state.evolver.save_tests(str(data["kind"]),str(data["name"]),data.get("tests",[])))
            elif path == "/api/skills/preview":
                self.json(self.state.skill_select.preview(str(data.get("text",""))[:5000],str(data.get("agent","auto"))))
            elif path == "/api/skills/all":
                self.json(self.state.skills.set_many(str(data.get("kind","skill")),str(data.get("q","")),str(data.get("filter","all")),data.get("enabled") is True,data.get("confirm") is True,str(data.get("avis",""))))
            elif path == "/api/skills/relecture/start":
                r=self.state.reviewer.add(str(data.get("kind","skill")),str(data.get("q","")),str(data.get("filter","all")),str(data.get("avis","")),data.get("redo") is True)
                self.json({**self.state.reviewer.status(),**r})
            elif path.startswith("/api/relecture/notes/"):
                self.json(self.state.reviewer.post_notes(path[len("/api/relecture/notes/"):],data))
            elif path == "/api/sens/start":
                self.json(self.state.sense.start(None if data.get("mots") is True else data.get("download") is True))
            elif path == "/api/reprendre":
                parts=data.get("parties")
                self.json(self.state.reprise.start(data.get("tout") is True,[str(x) for x in parts] if isinstance(parts,list) else None))
            elif path in ("/api/reprendre/pause","/api/reprendre/suite"):
                self.json(self.state.reprise.pause(path.endswith("pause")))
            elif path == "/api/reprendre/stop":
                self.json(self.state.reprise.stop())
            elif path == "/api/reprendre/rallumer":
                self.json(self.state.reprise.undo())
            elif path == "/api/sens/pause":
                self.json(self.state.sense.pause(data.get("paused") is True))
            elif path == "/api/sens/effacer":
                self.json(self.state.sense.erase())
            elif path == "/api/sens/lien":
                self.json(self.state.sense.link(str(data.get("a",""))[:60],str(data.get("b",""))[:60],data.get("on") is True))
            elif path == "/api/skills/relecture/pause":
                self.json(self.state.reviewer.pause(data.get("paused") is True))
            elif path == "/api/skills/relecture/stop":
                self.json(self.state.reviewer.stop())
            elif path == "/api/skills/undo":
                self.json(self.state.skills.undo_many())
            elif path == "/api/skills/index/start":
                self.json(self.state.skill_select.start_index(data.get("rebuild") is True,data.get("disabled") if isinstance(data.get("disabled"),bool) else None,data.get("download") is True))
            elif path == "/api/skills/index/pause":
                self.state.skill_select.index.paused=data.get("paused") is True;self.json(self.state.skill_select.index_status())
            elif path == "/api/skills/index/stop":
                self.state.skill_select.index.halt();self.json({"ok":True})
            elif path == "/api/skills/avis":
                cid=int(data.get("chat") or 0)
                if cid<0 or cid in self.state.evolutive.config.get("excluded_chats",[]):raise ValueError("Atlas n'apprend rien de cette discussion.")
                self.json(self.state.skill_select.vote(str(data.get("text",""))[:5000],str(data["id"]),data.get("ok") if isinstance(data.get("ok"),bool) else None))
            elif path == "/api/skills/avis/oublier":
                self.json(self.state.skill_select.choices.forget())
            elif path == "/api/skills/suggest":
                self.json(self.state.skill_select.suggest_for_folder(str(data["folder"])))
            elif path == "/api/skills/enable":
                ids=data.get("ids")
                if not isinstance(ids,list) or len(ids)>500:raise ValueError("Liste d'identifiants attendue.")
                self.json({"items":[self.state.skills.set_enabled(str(i),data.get("enabled",True) is True)["id"] for i in ids]})
            elif path == "/api/skills/import/local":
                self.json(self.state.skills.import_directory(data.get("directory",""),data.get("kind","both")))
            elif path == "/api/skills/import/config":
                self.json(self.state.skill_import.configure(data))
            elif path == "/api/skills/import/run":
                self.json(self.state.skill_import.trigger(data.get("repos") or None))
            elif path == "/api/packages/approve":
                self.json(self.state.studio.packages.approve(str(data.get("runtime","")),data.get("names"),data.get("approved",True) is not False))
            elif path == "/api/studio/start":
                self.json({"id":self.state.studio.start(data)})
            elif path == "/api/studio/retry":
                self.json({"id":self.state.studio.retry(str(data["id"]),str(data.get("model","auto")),int(data.get("attempts",3)))})
            elif path == "/api/studio/cancel":
                self.state.studio.cancel(str(data["id"]));self.json({"ok":True})
            elif path.startswith("/api/evo/"):
                evo=self.state.evolutive;name=path[len("/api/evo/"):]
                if name=="activate":r=evo.activate(data.get("mode"));evo.ensure_proposals();self.json(r)
                elif name=="mode":self.json(evo.set_mode(str(data.get("mode",""))))
                elif name=="deactivate":self.json(evo.deactivate())
                elif name=="pause":self.json(evo.pause())
                elif name=="resume":self.json(evo.resume())
                elif name=="emergency":self.json(evo.emergency())
                elif name=="rearm":self.json(evo.rearm())
                elif name=="limits":
                    limits=data.get("limits") or {};self.state.power.guard("guardian",limits)
                    evo.set_limits(limits);self.state.power.took("guardian");self.json(evo.status())
                elif name=="config":self.json(evo.configure(data))
                elif name=="observations/delete":self.json(evo.delete_observations(data.get("ids"),data.get("chat"),data.get("all") is True))
                elif name=="proposal":self.json(evo.answer_proposal(int(data["id"]),data.get("accept") is True))
                elif name=="network/restore":self.json(evo.restore_network(int(data["id"])))
                elif name=="teach":self.json(evo.teach(str(data.get("text",""))[:2000]))
                elif name=="ask":self.json(evo.ask(str(data.get("text",""))[:2000]))
                else:self.json({"error":"Adresse inconnue."},404)
            elif path == "/api/chat":
                # « Tableau de notes » : la question passe ici comme celle d'une personne, mais lui laisse la place si elle écrit.
                guest=self.state.tableau if data.get("tableau") is True and int(data["chat"])<0 and self.state.tableau.running else None
                if not (self.state.share.lend(guest) if guest else self.state.share.claim()):
                    self.json({"error":"Une autre génération est en cours."},409); return
                try:
                    ev=getattr(self.state.engine,"cancel_event",None)
                    if ev is not None and not guest:ev.clear()
                    self.state.engine.partial="";self.state.engine.partial_thinking=""
                    cid = int(data["chat"])
                    brief=cid<0   # v0.36.0 : conversation éphémère, rien n'est écrit ni appris
                    if not m.has_chat(cid):
                        raise ValueError("Conversation introuvable.")
                    user = str(data["message"])
                    asked=time.monotonic();clock=Clock();self.state.engine.calls.clear()   # v0.81.0 : routes.py
                    self.state.activity.say("question",f"Question reçue ({len(user)} caractères).",repeat=0)
                    ids=data.get("files") or []
                    if not isinstance(ids,list) or len(ids)>10:raise ValueError("10 fichiers joints maximum.")
                    files=attached=[self.state.files.get(str(i)) for i in ids]
                    # v0.9.4 : images jointes, montrées à un modèle qui voit.
                    cards=[card(f) for f in files]
                    images=[b for b in (self.state.files.image(f["id"]) for f in files if f.get("kind")=="Image") if b]
                    shown=user+("\n\n📎 "+", ".join(f["name"] for f in files) if files else "")
                    num_ctx = int(data.get("num_ctx",0))
                    num_predict = int(data.get("num_predict",0))
                    if num_ctx not in (0,4096,8192,16384,32768) or num_predict not in (0,1024,2048,4096,8192) or (num_ctx and num_predict>=num_ctx):
                        raise ValueError("Réglages de contexte/réponse incompatibles.")
                    evo=self.state.evolutive
                    native_plan=False
                    if evo.mode=="strict" and not files and not user.strip().startswith("="):
                        from .evolutive import native_router
                        native_plan=(native_router.split(user) is not None or native_router.synthesis.recognizes(user)
                                     or native_router.context_learning.recognizes(user)
                                     or native_router.structured_program.recognizes(user) or native_router.cooperation.recognizes(user)
                                     or native_router.learned_router.recognizes(user) or native_router.causal.recognizes(user) or native_router.native_skills.recognizes(user)
                                     or (native_router.document_question.parse(user) or (None,))[0]=="fr" or native_router.document_compare.recognizes(user) or native_router.document_synthesis.recognizes(user) or native_router.program_graph.recognizes(user) or native_router.autonomy_exam.recognizes(user))
                    offer_task=self.state.plus.task_offer(user) if not files and not brief and not native_plan else None
                    if offer_task:
                        # v0.36.0 : « chaque matin à 8 h, … » : Atlas propose une tâche, la personne confirme.
                        answer=self.state.plus.answer_offer(offer_task)
                        meta={"sources":[],"memory":[],"query":"","warnings":[],"model":"","task_offer":offer_task}
                        m.add_exchange(cid,user,answer,meta)
                        self.json({"answer":answer,"metadata":meta});return
                    extra=self.state.plus.ajouts.offer(user) if not files and not brief and not native_plan and not user.strip().startswith("=") else None
                    if extra:
                        # v0.89.0 : « ajoute un minuteur à Atlas » : Atlas montre son plan, la personne lance.
                        from .ajouts import offer_text
                        answer=offer_text(extra)
                        meta={"sources":[],"memory":[],"query":"","warnings":[],"model":"","ajout_offer":extra}
                        m.add_exchange(cid,user,answer,meta)
                        self.json({"answer":answer,"metadata":meta});return
                    seen=None if files or images or native_plan or user.strip().startswith("=") else self.state.core.answer(user)
                    if seen:
                        # v0.56.0 : « vois-tu mes téléphones ? » : l'état réel, sans IA qui devine.
                        meta={"sources":[],"memory":[],"query":"","warnings":[],"model":"","devices":True}
                        m.add_exchange(cid,user,seen,meta)
                        self.json({"answer":seen,"metadata":meta});return
                    seen=None if files or images or native_plan or user.strip().startswith("=") else self.state.conscience.answer(user,bool(m.messages(cid)))
                    if seen:
                        # v0.83.0 : « que fais-tu en ce moment ? » : ses vrais travaux, sans IA qui devine.
                        meta={"sources":[],"memory":[],"query":"","warnings":[],"model":"","conscience":True}
                        m.add_exchange(cid,user,seen,meta)
                        self.json({"answer":seen,"metadata":meta});return
                    from .erreurs import read as correction          # « non, 12 x 3 = 36 » corrige Atlas : ce n'est pas un calcul à refaire
                    solved=None if files or images or native_plan or user.strip().startswith("=") or correction(user) else evo.calculate(user)
                    if solved:
                        # Reconnu par un réseau créé par Atlas, puis calculé par une formule : aucune IA ne devine.
                        answer,info=solved
                        meta={"sources":[],"memory":[],"query":"","warnings":[],"model":"","reconnu":info}
                        paquets.emit("APP","s:interface",f"dnge:{info['réseau']}",f"Demande reconnue : {info['genre']}")
                        m.add_exchange(cid,user,answer,meta)
                        self.state.activity.say("question","Calcul reconnu par un réseau d'Atlas et fait par une formule, sans modèle de langage.",repeat=0)
                        self.json({"answer":answer,"metadata":meta});return
                    evo.user_active()   # Guardian suspend les moteurs : ta demande reste prioritaire
                    # Les experts validés ne remplacent ni un modèle choisi, ni un projet, ni les outils.
                    expert=None
                    native_ok=(evo.config.get("expert_chat") and not native_plan and not files and not images and not attached and not user.strip().startswith("=")
                        and data.get("model","auto") in ("","auto") and data.get("level","normal")=="normal"
                        and data.get("agent","auto") in ("","auto","none") and data.get("team") is not True
                        and data.get("web_mode","off") in ("off","auto") and data.get("persona","general")=="general"
                        and data.get("think") is not True
                        and not self.state.projects.project_of(cid))
                    if native_ok:
                        from .evolutive import expertise
                        record=not brief and cid not in evo.config.get("excluded_chats",[])
                        try:
                            expert=expertise.answer(evo.store,user,record=record)
                        except Exception:
                            # Un cache indisponible ne doit jamais interrompre le chat.
                            expert=None
                        if expert:
                            answer,meta=expert
                            meta.update(sources=[],memory=[],warnings=[],query="")
                            m.add_exchange(cid,user,answer,meta)
                            if record:
                                evo.observe(cid,user,answer)
                            self.state.activity.say("question","Réponse issue d'un réseau spécialisé, précalcul vérifié.",repeat=0)
                            self.json({"answer":answer,"metadata":meta});return
                    allow_memory=bool(data.get("use_memory",True)) and not brief and cid not in evo.config.get("excluded_chats",[])
                    if evo.mode=="strict" and not user.strip().startswith("="):
                        # Analyse extractive locale des documents, jamais de modèle en mode strict.
                        from .evolutive import document_skill
                        if files or images or attached:
                            own=document_skill.answer(user,files,"strict") if not images else None
                            if own is None:
                                own=("Mode indépendance stricte : l'analyse de fichiers et d'images par un modèle est désactivée.", {"acee":True,"mode":"strict","llm":False,"unknown":True})
                        else:
                            from .evolutive import native_router
                            own=native_router.answer(m,evo,cid,user,allow_memory=allow_memory,library=self.state.skills)
                    else:
                        own=None if user.strip().startswith("=") or files else evo.chat_answer(user,prefer_native=native_ok,allow_memory=allow_memory)
                        # En évolution/autonomie, les sources sont retournées uniquement sur demande
                        # explicite et choix automatique : aucun remplacement d'un modèle choisi.
                        if not own and native_ok and evo.mode in ("évolution","autonomie"):
                            from .evolutive import native_answers
                            own=native_answers.answer(m,user,evo.mode,allowed=allow_memory,explicit_only=True)
                    if own:
                        # Autonomie partielle (compétence validée) ou indépendance stricte : aucun LLM appelé.
                        answer,meta=own
                        m.add_exchange(cid,shown if files else user,answer,meta,cards if files else ())
                        # Le natif observe la demande autorisée, jamais sa propre réponse
                        # comme si elle provenait d'une vérification indépendante.
                        if allow_memory and not files and meta.get("route") not in ("plan natif multi-demandes","synthèse inductive locale",
                                                                "contexte et correction natifs","programme structuré natif","coopération native 067",
                                                                "routeur neuronal appris 067","raisonnement causal natif 067","savoir-faire natif 067",
                                                                "synthèse documentaire par aspects","graphe de programme natif","examen multimoteur natif"):
                            try:
                                evo.observe(cid,user,"")
                            except Exception as exc:
                                print("Observation ACEE native :",repr(exc),file=sys.stderr)
                        self.state.activity.say("question","Réponse donnée par ACEE, sans modèle de langage.",repeat=0)
                        self.json({"answer":answer,"metadata":meta});return
                    if data.get("pcb") is not False and not user.strip().startswith("="):
                        # v0.51.0 : le circuit se fait ici, dans la réponse. L'Atelier PCB reste l'endroit pour tout régler à la main.
                        made=self.state.pcb.chat_reply(cid,user,shown,attached,cards,is_online(str(data.get("model","auto"))))
                        if made:
                            self.json({"answer":made[0],"metadata":made[1]});return
                    if data.get("create") is not False and evo.mode!="strict":
                        # v0.39.0 : « crée un agent qui… » : l'IA locale rédige la fiche, un clic l'ajoute à Atlas.
                        from .createur import wants as wants_card
                        kinds=wants_card(user)
                        if kinds:
                            self.state.progress="Atlas rédige "+("le skill et l'agent…" if len(kinds)>1 else "le skill…" if kinds[0]=="skill" else "l'agent…")
                            creator=self.state.plus.creator
                            asked_model=str(data.get("model","auto"))
                            items=creator.draft(kinds,user,"\n\n".join(f["name"]+" :\n"+str(f.get("text",""))[:6000] for f in attached)[:12000],creator.usable(asked_model) or "auto")
                            answer=creator.answer(items)
                            meta={"sources":[],"memory":[],"query":"","warnings":[],"model":"","creation":{"items":items,"added":[]},
                                  "files":[{"id":f["id"],"name":f["name"],"kind":f["kind"]} for f in attached]}
                            m.add_exchange(cid,shown,answer,meta,cards)
                            self.json({"answer":answer,"metadata":meta});return
                        # v0.70.0 : « apprends sur Internet comment… » : l'explorateur part lire, puis écrit une fiche et un skill avec leurs sources.
                        from .savoir_web import wants as wants_learning
                        topic=wants_learning(user) if not attached else ""
                        if topic:
                            try:
                                self.state.explorer.start(topic)
                                answer="Je pars lire des pages web sur **"+topic+"**. Tu peux continuer à discuter.\n\nÀ la fin, j'écris une fiche où chaque point cite sa source, et un skill si les pages décrivent une vraie méthode. Tu peux suivre la lecture dans **Explorateur web**, partie « Journal »."
                            except ValueError as exc:
                                answer="Je ne peux pas partir apprendre maintenant : "+str(exc)
                            meta={"sources":[],"memory":[],"query":"","warnings":[],"model":""}
                            m.add_exchange(cid,shown,answer,meta,cards)
                            self.json({"answer":answer,"metadata":meta});return
                    model=str(data.get("model","auto"))
                    helper=str(data.get("agent","auto"))
                    if model in ("","auto") and helper not in ("","auto","none") and data.get("skills_mode","auto")!="off" and not data.get("files"):
                        # v0.39.0 : l'IA préférée de l'agent choisi à la main, si elle est installée.
                        model=self.state.plus.creator.usable(self.state.skills.get(helper).get("ia")) or model
                    level=str(data.get("level","normal"))
                    if level not in LEVELS:raise ValueError("Niveau inconnu.")
                    # v0.81.0 : une réponse approuvée revient telle quelle pour la même question, au début d'une discussion. « Régénérer » en demande une nouvelle.
                    if not brief and not guest and not files and not images and level=="normal" and not is_online(model) and data.get("web_mode","off") in ("off","auto") and data.get("use_memory",True) and data.get("team") is not True and data.get("think") is not True and data.get("experts") is not True and str(data.get("agent","auto"))=="auto" and evo.mode!="strict" and not user.strip().startswith("="):
                        setup=self.state.answer_setup(cid,model,data)
                        if data.get("again") is True:self.state.routes.drop_answer(user,setup)
                        elif not m.messages(cid):
                            kept,route=self.state.routes.answer(user,setup,m)
                            if kept:
                                meta={"sources":[],"memory":[],"query":"","warnings":[],"model":"","kept":route["born"]}
                                m.add_exchange(cid,user,kept,meta)
                                self.state.activity.say("question","Réponse approuvée redonnée tout de suite, sans IA.",repeat=0)
                                self.json({"answer":kept,"metadata":meta});return
                    if user.strip().startswith("="):level="normal"
                    if level!="normal":
                        # v0.22.0 : passe avant le menu « Modèle », y compris avant une IA en ligne : rien ne part sur Internet vers elle.
                        chosen_row=self.state.uncensored_view()["model"]
                        if not chosen_row:raise ValueError("Le modèle sans refus adapté à ce PC n'est pas installé : remets le niveau « Normal », puis choisis de nouveau « Non censuré » pour le télécharger.")
                        model=chosen_row["name"]
                    advice=[]
                    # v0.11.0 : IA en ligne. Seuls partent la demande, les échanges en ligne précédents et, avec accord, les fichiers joints.
                    online=is_online(model) and not user.strip().startswith("=")
                    if online:
                        if evo.mode=="strict":raise ValueError("Mode indépendance stricte : aucune IA en ligne.")
                        if files and data.get("online_files") is not True:
                            raise ValueError("Ces fichiers partiraient en ligne : donne ton accord, ou choisis un modèle local.")
                    pid=self.state.projects.project_of(cid)
                    if pid and not online and not user.strip().startswith("="):
                        # Projet : instructions + mémoire dans le système, connaissances pertinentes comme données.
                        block,knowledge,_=self.state.projects.context(pid,user)
                        files=files+knowledge
                    if not online and not user.strip().startswith("="):
                        sheet=self.state.pcb.chat_sheet(cid,user)     # une question sur le circuit de la conversation : l'IA le relit
                        if sheet:files=files+[sheet]
                    vision_note="";offer=None;routing=None;team=None
                    if not user.strip().startswith("="):
                        if model in ("","auto") and not online and evo.mode!="strict":
                            # v0.31.0 : une question courte garde le sujet, donc l'IA, de la réponse précédente.
                            last=next((x["metadata"].get("routing") for x in reversed(m.messages(cid)) if x["role"]=="assistant" and x.get("metadata")),None)
                            routing=self.state.router.route(user,bool(attached) and not images,last)
                            model=routing["model"]
                        model,num_ctx,num_predict,profile=self.state.engine.resolve(model,num_ctx,num_predict)
                        eng=self.state.engine
                        if images and online:
                            vision_note="L'image n'a pas été envoyée à l'IA en ligne : seule sa description l'a été (taille, texte lu)."
                            images=[]
                        elif images and hasattr(eng,"capabilities") and "vision" not in eng.capabilities(model):
                            seeing=eng.vision_models()
                            if seeing:
                                eyes=self.state.router.eyes(seeing) or self.state.vision_model(seeing)
                                vision_note=f"{model} ne voit pas les images : réponse donnée par {eyes}, un modèle qui voit. Ton modèle habituel reprend au message suivant."+(" Il garde ses refus habituels." if is_uncensored(model) else "")
                                model,num_ctx,num_predict,profile=eng.resolve(eyes,num_ctx,num_predict)
                            else:
                                offer=self.state.vision_offer();images=[]
                                if all(f.get("kind")=="Image" and vision.OCR_MARK not in f["text"] for f in attached):
                                    # Rien à lire : proposer le modèle qui voit, au lieu de faire deviner celui qui ne voit pas.
                                    answer=vision.answer_without_eyes(offer)
                                    meta={"sources":[],"memory":[],"query":"","warnings":[],"model":"","vision_offer":offer,
                                          "files":[{"id":f["id"],"name":f["name"],"kind":f["kind"]} for f in attached]}
                                    m.add_exchange(cid,shown,answer,meta,cards)
                                    self.json({"answer":answer,"metadata":meta});return
                                files=[{**f,"text":vision.NOT_SHOWN+f["text"]} if f.get("kind")=="Image" else f for f in files]
                                vision_note="Aucun modèle installé ne voit les images : Atlas n'a utilisé que leur description et le texte lu dedans."
                        if data.get("team") is True and not online and not images and not is_uncensored(model):
                            from .collaboration import Team
                            from .sandbox import run_snippet
                            team=Team(self.state.engine,self.state.router,progress=self.progress,
                                run=lambda lang,code:run_snippet(lang,code,hw=self.state.engine.refresh_hardware(),timeout=30,cancel=ev))
                        if data.get("experts") is True and not online:
                            self.state.progress="Experts réseau : demandes parallèles…"
                            advice=self.state.cluster.consult(user)
                    skills_context,skills_used="",[]
                    # v0.71.0 : une toute petite IA perd le fil sous de longues consignes ; elle ne reçoit que l'agent choisi par la personne, ou de quoi faire une page.
                    if not online:self.state.routes.ready(model,clock)
                    clock.mark("comprendre")
                    timed=self.state.routes if not brief and not guest and not online and not user.strip().startswith("=") else None
                    found=self.state.search_early(cid,user,clock) if timed and data.get("use_memory",True) and (num_ctx or 8192)>2048 and data.get("skills_mode","auto")!="off" else None
                    tiny=not online and not user.strip().startswith("=") and hasattr(self.state.engine,"tiny") and self.state.engine.tiny(model)
                    picked=str(data.get("agent","auto"))
                    project_block=block if pid and not online and not user.strip().startswith("=") else ""
                    if not online and not user.strip().startswith("=") and data.get("skills_mode","auto")!="off" and (not tiny or picked not in ("auto","none","") or wants_page(user)):
                        self.state.progress="Choix des skills et de l'agent…"
                        agent,chosen=self.state.skill_select.select(user,picked,num_ctx=num_ctx or 8192,history=m.messages(cid))
                        skills_context=context_block(agent,chosen,num_ctx or 8192)
                        skills_used=([agent] if agent else [])+chosen if skills_context else []
                        if skills_used and not brief and cid not in evo.config.get("excluded_chats",[]):self.state.skill_select.choices.used([x["id"] for x in skills_used])
                    clock.mark("recherches")
                    self.state.using={"agent":next((s["name"] for s in skills_used if s["kind"]=="agent"),""),"skills":[s["name"] for s in skills_used if s["kind"]=="skill"],"model":model,"end":0}
                    if project_block:skills_context=project_block+("\n\n"+skills_context if skills_context else "")
                    # v0.9.2 : mémoire personnelle (souvenirs) et style de réponse, avant le projet et les skills.
                    remembered=None
                    if not user.strip().startswith("="):
                        remembered=None if brief else self.state.personal.remember_command(user)
                        personal_block="" if brief else self.state.personal.context(private=not online)
                        if personal_block:skills_context=personal_block+("\n\n"+skills_context if skills_context else "")
                    # v0.13.0 : direction d'Atlas, en dernier car un petit modèle suit mieux les consignes proches de la question.
                    direction_left=0
                    if not user.strip().startswith("="):
                        rules,direction_left=self.state.direction.context(online=online,limit=4000 if (num_ctx or 8192)>=8192 else 1500)
                        if rules:skills_context=(skills_context+"\n\n" if skills_context else "")+rules
                    # v0.9.7 : outils des connecteurs MCP activés (sauf calculatrice « = »).
                    tools,tool_errors=None,[]
                    if not online and not user.strip().startswith("=") and data.get("connectors",True) is not False and self.state.connectors.active():
                        # v0.79.0 : seuls les plugins utiles à cette demande sont montrés au modèle, et aucun ne démarre avant d'être appelé.
                        self.state.progress="Choix des plugins…"
                        picked_servers,picked_plugins=self.state.plus.plugins.select(user,m.messages(cid))
                        if picked_servers:
                            tools=self.state.connectors.tool_specs(tool_errors,only=picked_servers,text=user,limit=28) or None
                            for info in (tools or {}).values():info["plugin"]={**self.state.plus.plugins.label(info["server"]),"server":info["server"]}
                            if tools and not brief and data.get("use_memory",True):
                                learnt=self.state.plus.plugins.lessons(picked_plugins,user)
                                if learnt:skills_context=(skills_context+"\n\n" if skills_context else "")+learnt
                        if is_uncensored(model):tools=ask_first(tools)
                    plugin_offer=None
                    if not online and not user.strip().startswith("=") and data.get("connectors",True) is not False and not is_uncensored(model) and evo.mode!="strict" and not images:
                        try:plugin_offer=self.state.plus.plugins.offer(user,cid,tools or ())
                        except Exception as exc:print("Plugins :",repr(exc),file=sys.stderr)
                        if plugin_offer:skills_context=(skills_context+"\n\n" if skills_context else "")+self.state.plus.plugins.offer_note(plugin_offer)
                    if not online and not user.strip().startswith("=") and data.get("connectors",True) is not False and evo.mode!="strict" and not is_uncensored(model):
                        tools={**(tools or {}),**self.state.plus.chat_tools(user)} or None
                    sees=bool(tools) and hasattr(self.state.engine,"capabilities") and "vision" in self.state.engine.capabilities(model)
                    if team:
                        domain=(routing or {}).get("domain") or detect(user,bool(attached))   # l'IA choisie à la main répond, les autres l'aident
                        prepared=team.plan(user,self.state.router.route("",domain="raisonnement")["model"])
                        if ev is not None and ev.is_set():raise ValueError("Demande arrêtée.")
                        if prepared:skills_context=(skills_context+"\n\n" if skills_context else "")+prepared
                    # v0.50.0 : fiches de dépannage livrées avec Atlas et bibliothèques téléchargées, si la question parle d'électronique.
                    knowledge=("",{})
                    if not user.strip().startswith("="):
                        rows=m.messages(cid)[-2:]
                        before=(rows[0]["content"],((rows[1].get("metadata") or {}).get("savoir") or {}).get("fiches")) if len(rows)==2 and rows[1]["role"]=="assistant" else ()
                        knowledge=self.state.plus.savoir.consult(user,before,None if online else self.state.engine,model,num_ctx or 8192,self.progress,libraries=not online)
                    again=[]
                    if not online and not attached and not images and not user.strip().startswith("="):
                        # v0.71.0 : les fichiers du message d'avant restent lisibles quand la suite en parle.
                        for fid in reprise.joined_before(user,m.messages(cid)):
                            try:again.append(self.state.files.get(fid))
                            except ValueError:pass                 # supprimé depuis
                        files=files+again
                    clock.mark("outils")
                    with (self.state.online.allow("chat") if online else nullcontext()) as scope:
                      answer, meta = reply(self.state.engine,m,cid,user,model,
                        web_mode=data.get("web_mode","off"), persona=data.get("persona","general"),
                        use_memory=bool(data.get("use_memory",True)) and not brief,progress=self.progress,
                        num_ctx=num_ctx or 8192,num_predict=num_predict or 2048,expert_advice=advice,
                        skills_context=skills_context,skills_used=skills_used,files=files,files_dir=self.state.files.dir,think=data.get("think") is True,images=images,
                        tools=tools,call_tool=lambda info,args:self.state.plus.call(info,args,sees),
                        approve=self.state.ask_approval,level=level if is_uncensored(model) else "normal",knowledge=knowledge,devices="" if online else "\n\n".join(x for x in (self.state.core.brief(user),self.state.conscience.brief(user)) if x),
                        auto_think=data.get("auto_think",True) is not False,
                        inventory=lambda:fidelite.inventory(self.state,model),
                        keep_picture=None if brief else lambda name,raw:card(self.state.files.upload(name,fidelite.to_b64(raw))),
                        coherence_mode=self.state.hub.mode if not team and data.get("skills_mode","auto")!="off" and not is_uncensored(model) else "eco",
                        excluded_chats=evo.config.get("excluded_chats",[]),mistakes=self.state.mistakes,tiny=tiny,
                        clock=clock,routes=timed,found=found)
                    if timed:
                        # Le temps des étapes, jamais le texte. Une réponse arrêtée ne compte pas.
                        timed.split(clock,list(self.state.engine.calls))
                        meta["temps"]={k:round(v,2) for k,v in clock.spent.items() if v>=.05}
                        meta["routes"]=[KINDS[i.split(":")[0]][0] for i,(use,_) in clock.arms.items() if use]
                        try:timed.finish(clock,cid,model,bool(m.messages(cid)),bool(meta.get("misread")),bool(meta.get("metrics",{}).get("cancelled")))
                        except (OSError,ValueError) as exc:print("Routes :",repr(exc),file=sys.stderr)
                    if again:meta["files_again"]=[f["name"] for f in again]
                    if not user.strip().startswith("="):
                        meta["llm"]=True
                    if not brief and not user.strip().startswith("="):
                        coh=meta.get("coherence") or {}
                        self.state.journal.context_exam()
                        self.state.journal.add(**{"réponses":1,"à_côté":bool(meta.get("misread")),"réflexions":bool(meta.get("auto_think")),"manuel":bool(meta.get("manual")),
                            "rappels_contextuels":bool(coh.get("contextual_recall")),"relectures_coherence":coh.get("status")=="reviewed","alertes_coherence":len(coh.get("issues",[]))})
                    if routing:meta["routing"]={k:routing[k] for k in ("domain","label","why","learned") if k in routing}
                    if meta.get("metrics",{}).get("tokens_per_sec"):self.state.parc.last_speed={k:meta["metrics"].get(k) for k in ("model","tokens_per_sec","timestamp")}
                    if team and not meta.get("metrics",{}).get("cancelled"):
                        facts="\n\n".join([str(f.get("text",""))[:2500] for f in files]+[s["excerpt"][:1200] for s in meta["sources"]])
                        answer=team.finish(user,answer,model,domain,facts)
                        meta["team"]=team.report(domain,model)
                        meta["warnings"].extend(team.notes)
                    if data.get("team") is True and not team and not user.strip().startswith("="):
                        meta["warnings"].append("« Travail à plusieurs » ne sert pas ici : il ne marche ni avec une image, ni avec une IA en ligne ou sans refus.")
                    if any(f.get("kind")=="Image" for f in attached) and not user.strip().startswith("="):meta["image"]=True
                    if online:
                        used=scope["used"][-1]   # le routeur a pu changer d'IA, ou finir sur le modèle local
                        meta["model"]=used["label"]
                        meta["online"]={"provider":used["provider"],"local":used["local"],"skipped":scope["skipped"]}
                        meta.setdefault("warnings",[]).extend(scope["notes"])
                        stats=meta.get("metrics",{})
                        if not used["local"] and not brief and self.state.online.config["learn"] and not meta.get("image") and not stats.get("cancelled") and not stats.get("truncated"):
                            # Une réponse appuyée sur des pages web ou des fichiers reste en mémoire, sans servir à l'entraînement.
                            meta["online"]["lesson"]=self.state.lessons.add(user,answer,source="recherche" if meta["sources"] else "chat",
                                provider=used["provider"],model=used["label"],trainable=used["trainable"] and meta["standalone"] and not meta["sources"] and not files)
                    if timed and not files and data.get("think") is not True and str(data.get("agent","auto"))=="auto" and level=="normal":meta["plain"]=self.state.answer_setup(cid,str(data.get("model","auto")),data)
                    if not online and is_uncensored(model) and not user.strip().startswith("="):meta["uncensored"]=True;meta["level"]=level
                    if tool_errors:meta.setdefault("warnings",[]).extend(tool_errors)
                    if plugin_offer:meta["plugin_offer"]=plugin_offer
                    if skills_used:
                        by_plugin=self.state.plus.plugins.skills_used(skills_used)
                        if by_plugin:meta["plugins"]=by_plugin
                    if direction_left:meta.setdefault("warnings",[]).append(f"Direction d'Atlas trop longue pour ce modèle : {direction_left} élément(s) ignoré(s).")
                    if vision_note:meta.setdefault("warnings",[]).insert(0,vision_note)
                    if offer:meta["vision_offer"]=offer
                    if images and not user.strip().startswith("="):meta["vision"]={"model":model,"images":len(images)}
                    if ev is not None:ev.clear()
                    if remembered:meta["remembered"]=remembered
                    try:
                        note=evo.hybrid_note(user,allow_memory=allow_memory)
                        if note:
                            meta["acee"]=note
                            answer+=f"\n\n— Vérification ACEE (sans LLM, confiance {note['confiance']:.0%}) : {note['texte']}"
                    except Exception as exc:
                        print("ACEE (hybride) :",repr(exc),file=sys.stderr)
                    try:
                        # Une conversation éphémère, exclue, sans mémoire ou sans refus n'apprend rien.
                        if not brief and data.get("use_memory",True) and not files and not meta.get("uncensored") and cid not in evo.config.get("excluded_chats",[]) and not meta.get("metrics",{}).get("cancelled") and not user.strip().startswith("="):
                            learned=self.state.mistakes.from_chat(user,m.messages(cid))
                            if learned:
                                meta["erreur"]=learned
                                if learned["key"]:self.state.journal.add(corrections=1);self.state.activity.say("apprentissage","Correction retenue : une fiche et un exercice créés.",repeat=0)
                    except Exception as exc:print("Erreurs corrigées :",repr(exc),file=sys.stderr)
                    m.add_exchange(cid,shown,answer,meta,cards)
                    self.state.activity.say("question",f"Réponse envoyée en {time.monotonic()-asked:.0f} s"+(" (arrêtée par toi)." if meta.get("metrics",{}).get("cancelled") else "."),repeat=0)
                    if brief:pass
                    elif pid and self.state.projects.memory_due(pid):
                        threading.Thread(target=self.state.refresh_project_memory,args=(pid,model),daemon=True).start()
                    elif not user.strip().startswith("=") and self.state.personal.learn_due():
                        threading.Thread(target=self.state.refresh_personal,args=(model,),daemon=True).start()
                    try:
                        if not brief and not meta.get("uncensored"):evo.observe(cid,user,"" if meta.get("image") else answer)   # n'apprend rien d'un modèle sans refus
                    except Exception as exc:print("Observation ACEE :",repr(exc),file=sys.stderr)
                    self.json({"answer":answer,"metadata":meta})
                finally:
                    self.state.progress = ""
                    if self.state.using:self.state.using["end"]=time.time()
                    if guest:self.state.share.give(guest)
                    ev=getattr(self.state.engine,"cancel_event",None)
                    if ev is not None:ev.clear()   # ne pas arrêter les tâches de fond qui suivent
                    self.state.chat_lock.release()
            else:
                self.json({"error":"Adresse inconnue."},404)
        except (KeyError, ValueError, OllamaError, OSError, RuntimeError) as exc:
            self.state.activity.say("erreur","Demande refusée : "+str(exc))
            # v0.34.0 : l'interface demande le mot de passe, ou propose le format le plus proche.
            self.json({"error":str(exc),**({"password":True} if isinstance(exc,PasswordNeeded) else {}),
                       **({"nearest":exc.nearest} if getattr(exc,"nearest","") else {})},400)
        except Exception as exc:
            self.state.activity.say("erreur",f"Erreur interne : {type(exc).__name__}.")
            self.state.journaux.crash(exc,"Demande "+urlsplit(self.path).path)
            self.json({"error":f"Erreur interne : {type(exc).__name__}. Le détail est dans « Paramètres », « Journaux »."},500)
            print("Erreur interne :",repr(exc),file=sys.stderr)

    def progress(self, text):
        self.state.progress = text


def main():
    parser = argparse.ArgumentParser(description="Atlas IA Local")
    parser.add_argument("--data-dir", type=Path, default=DATA)
    parser.add_argument("--port", type=int, default=0, help="Port de l'interface (0 = automatique)")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--no-ollama", action="store_true",help="Utiliser uniquement un moteur GGUF local, par exemple sur Android.")
    args = parser.parse_args()
    from . import instance
    from .setup_auto import printable
    printable()
    lock = instance.acquire(args.data_dir)
    if lock is None:
        url = instance.running(args.data_dir).get("url", "")
        print(f"Atlas est déjà ouvert{' : ' + url if url else ''}.",flush=True)
        if args.no_browser:sys.exit(instance.ALREADY_RUNNING)   # Atlas-IA.exe propose alors de fermer l'autre
        if url:webbrowser.open(url)
        return
    from . import mesdonnees
    mesdonnees.resume(mesdonnees.Places(data=args.data_dir))   # « Reprendre mes données » : avant d'ouvrir la base
    essai = os.getenv("ATLAS_ESSAI")=="1"   # v0.63.0 : copie de travail ouverte à côté (programme.py) : elle n'installe rien et ne touche pas aux raccourcis
    state = State(args.data_dir, autostart_setup=not essai)
    server = AppServer(("127.0.0.1",args.port),Handler)
    server.state = state
    url = f"http://127.0.0.1:{server.server_port}/"
    instance.announce(lock,url)
    print(f"\nAtlas IA Local — interface : {url}\nDonnées : {state.path}\n"
          "Ne ferme pas cette fenêtre pendant l'utilisation. Ctrl+C pour arrêter.\n",flush=True)
    state.tableau.port = server.server_port
    state.plus.start(("127.0.0.1",server.server_port))
    if not essai:state.parc.start()
    # Sans console (Atlas-IA.exe), l'activité défile dans une fenêtre noire à part ; avec DEMARRER.bat /console, ici même.
    from . import __version__
    from .activity import Watcher
    console = bool(sys.stdout and sys.stdout.isatty())
    state.activity.echo = console
    state.activity.say("atlas",f"Atlas {__version__} démarre ({time.strftime('%d/%m/%Y')}).")
    state.watcher = Watcher(state,state.activity)
    state.watcher.start()
    if not essai:state.conscience.start()
    state.journaux.listen()
    if os.name=="nt" and not console and args.no_browser and state.activity.at_start and not essai:
        try:state.activity.open_window(focus=False)
        except OSError as exc:print("Fenêtre d'activité :",exc,file=sys.stderr)
    if not args.no_ollama and not essai:
        threading.Thread(target=state.engine.start_and_resume,daemon=True).start()
        threading.Thread(target=state.hub.daily,args=(threading.Event(),),daemon=True).start()   # v0.28.0 : nouveautés des IA installées
    # v0.9.8 : les anciens raccourcis (DEMARRER.bat, icône Windows) pointent vers Atlas-IA.exe et son icône.
    from .raccourcis import reparer as reparer_raccourcis
    if not essai:threading.Thread(target=reparer_raccourcis,kwargs={"log":print},daemon=True).start()
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nArrêt d'Atlas…")
    finally:
        server.server_close()
        state.close()
        lock.close()


if __name__ == "__main__":
    main()
