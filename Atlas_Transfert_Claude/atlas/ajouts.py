"""Mes ajouts (v0.89.0) : les fonctions qu'Atlas s'ajoute à la demande de la personne.

Un ajout est un petit module à part : une page (HTML, CSS, JavaScript) rangée dans les données, jamais dans le programme.
Il n'abîme donc pas le reste d'Atlas, et une mise à jour ne l'efface pas.

1. ``start`` : l'IA locale écrit le module. ``check`` refuse ce qui ne pourra pas marcher.
2. L'écran d'Atlas l'ouvre dans un cadre caché, remplit ses champs et appuie sur ses boutons, puis appelle ``report``.
   Un essai raté revient à l'IA avec la raison, ``TRIES`` fois au plus.
3. ``install`` : seulement la personne, avec l'empreinte de ce qu'elle a essayé. La version d'avant est gardée.

Le cadre a une origine opaque et sa propre politique : ni Internet, ni fichiers, ni réglages, ni jeton d'Atlas. Il ne parle à Atlas
que par les quatre fonctions de ``BRIDGE``. Ce qui touche à l'écran ou au fonctionnement d'Atlas passe par ``programme.py``.
"""
import hashlib
import json
import re
import secrets
import shutil
import threading
import time
from pathlib import Path

from .artifacts import Artifacts
from .background import Stopped
from .fidelite import plain
from .worker import secure_write

TRIES = 3
MAX_PAGE, MAX_DATA, MAX_COUNT = 200_000, 500_000, 100
STATES = ("", "travail", "essai", "pret", "rate")
POLICY = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; media-src data: blob:; font-src data:; connect-src 'none'; "
          "frame-src 'none'; form-action 'none'; base-uri 'none'; frame-ancestors 'self'; sandbox allow-scripts allow-forms")

# ------------------------------------------------------------------ comprendre « ajoute … à Atlas »
ADD = r"(?:r?ajout\w*|integr\w*|cree\w*|creer|fabriqu\w*|code\w?|coder|programm\w*|invent\w*|install\w*|developp\w*)"
HOME = r"(?:(?:a|dans|pour|chez) (?:atlas|altas|ton (?:programme|interface|logiciel|appli\w*|menu|propre code)|toi(?: meme)?)\b)"
ASKED = re.compile(rf"\b{ADD}\b.{{2,400}}\b{HOME}|\b(?:r?ajout\w*|integr\w*|cree|code|programme|installe) (?:toi|te|t)\b.{{3,}}"
                   rf"|{HOME}.{{0,12}}\b(?:r?ajout\w*|integr\w*)\b.{{3,}}|\b(?:modifi\w*|chang\w*|amelior\w*|corrig\w*) (?:ton (?:programme|interface|propre code)|(?:le (?:programme|code)|l interface) d atlas)\b.{{4,}}"
                   r"|\b(?:t|te) (?:r?ajout\w*|integr\w*|code\w?|coder|programm\w*) (?:une?|le|la|des|de)\b.{3,}")
HOW = re.compile(r"^(?:comment|pourquoi|quand|ou|qui|combien|quel\w*|a quoi|c est quoi|qu est ce)\b")
# Ce que d'autres fonctions d'Atlas rangent déjà : un document, un skill, une IA…
OTHER = re.compile(rf"\b{ADD} (?:toi |moi |te |t )?(?:(?:une?|le|la|les|l|ce|cet|cette|ces|mes|mon|ma|des|du|de|nouve\w+|autre) ){{0,3}}"
                   r"(?:documents?|fichiers?|dossiers?|pdf|notes?|souvenirs?|fiches?|memoire|informations?|infos?|corrections?|skills?|agents?|plugins?|connecteurs?|ia|modeles?|llm|sites?|liens?|photos?|images?"
                   r"|pc|telephones?|appareils?|taches?|rappels?|autoris\w*|acces|cles?|voix|themes? de veille|textes?|resumes?|logos?|recherches?|lettres?|presentations?|pcb|schemas?|cours|histoires?|poemes?)\b")
EMPTY_ASK = re.compile(r"\b(?:des|de nouvelles|plusieurs|d autres|une|la|les|tes|ses) (?:nouvelles? )?(?:fonctions?|fonctionnalites?|options?|choses|trucs|modules?)(?: (?:toi|a|dans|sur|pour) .{0,25})?$")
SCREEN = re.compile(r"\b(?:boutons?|menus?|ecran|interface|themes?|couleurs?|police|barre|onglets?|fenetres?|reglages?|parametres?|discussions?|conversations?|chat|zone de texte|reponses?|icones?|manuel|memoire|moteur)\b")
CHANGE = re.compile(r"\b(?:modifi\w*|chang\w*|amelior\w*|corrig\w*|repar\w*|enlev\w*|supprim\w*|retir\w*)\b")
OPEN = re.compile(r"^(?:peux tu |tu peux )?(?:ouvr\w*|lanc\w*|affich\w*|montr\w*|demarr\w*) (?:moi )?(?:le |la |l |les |mon |ma |mes |ton |ta )?(?:ajout |fonction |module )?(.{2,60}?)(?: (?:stp|svp|s il te plait))?$")


def wanted(text):
    """{"goal", "way"} si la personne demande une fonction pour Atlas lui-même. ``way`` : « module » ou « programme »."""
    t = plain(text).replace("?", " ").strip(" .")
    if not 8 <= len(t) <= 2000 or "```" in text or HOW.match(t) or not ASKED.search(t) or OTHER.search(t) or EMPTY_ASK.search(t):
        return None
    core = SCREEN.search(t) or CHANGE.search(t) and not re.search(r"\br?ajout\w*", t)
    return {"goal": " ".join(str(text).split())[:2000], "way": "programme" if core else "module"}


PLANS = {"module": ("J'écris la fonction dans un petit module à part, avec l'IA de ton PC.", "Je l'essaie tout seul et je corrige mes erreurs, trois essais au plus.", "Tu l'essaies. Elle n'entre dans Atlas que si tu cliques « Installer »."),
         "programme": ("Je copie mon programme, et je travaille dans la copie.", "Je lance tous mes tests. S'ils échouent, je corrige, deux fois au plus.", "Tu relis et tu essaies. Rien n'est installé sans ton clic.")}


def offer_text(offer):
    """Le petit plan montré dans la discussion, sans IA."""
    if offer.get("open"):
        return f"« {offer['name']} » est dans tes ajouts."
    why = "C'est une fonction nouvelle : elle peut vivre à part." if offer["way"] == "module" else "Cette demande touche à l'écran ou au fonctionnement d'Atlas : il faut modifier son programme."
    return f"**Oui, je peux me l'ajouter.** {why}\n\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(PLANS[offer["way"]], 1)) + "\n\nRien ne démarre avant ton clic."


# ------------------------------------------------------------------ écrire un module
RULES = """Tu écris une fonction pour Atlas, un assistant en français. Elle tient dans UNE page autonome, affichée dans un cadre d'Atlas.
Réponds avec un seul bloc ```html, complet, sans rien avant ni après :
1. <title>Nom court de la fonction</title>, puis <!-- une phrase qui dit à quoi elle sert -->
2. le HTML, avec des textes en français, des <label> et des <button>
3. un <script> classique, sans « type=module »
Règles :
- Aucune adresse Internet, aucun fichier à part, aucune bibliothèque. Tout est dans la page.
- Atlas met déjà en forme textes, champs et boutons. N'ajoute que le <style> nécessaire, avec var(--fond), var(--texte), var(--carte), var(--trait), var(--accent).
- Pour lire ce que la personne écrit : document.getElementById("champ").value, au moment du clic.
- Pour garder une valeur d'une fois sur l'autre : atlas.ecrire("cle", valeur). Pour la relire à l'ouverture : atlas.lire("cle", valeurParDefaut). Ces deux fonctions ne lisent jamais un champ.
- Pour prévenir la personne : atlas.avertir("texte"). Pour poser une question à l'IA : const r = await atlas.demander("question").
- Pour une durée, compte en secondes avec setInterval toutes les 1000 ms, et lis le champ quand la personne démarre.
- Gère les champs vides et les valeurs fausses avec un message, sans erreur.
- N'écris aucun test et aucune fonction de test : Atlas remplit les champs et appuie lui-même sur les boutons."""
SAMPLE = """<title>Compteur</title><!-- Compte des objets, un par un ou par paquets. -->
<h1>Compteur</h1>
<label for="pas">Combien à la fois</label>
<input id="pas" type="number" min="1" value="1">
<p id="total" role="status"></p>
<button id="plus">Ajouter</button> <button id="zero">Remettre à zéro</button>
<script>
let n = atlas.lire("n", 0);
function suivant(x, pas) { return x + pas; }
function montrer() { document.getElementById("total").textContent = "Total : " + n; atlas.ecrire("n", n); }
document.getElementById("plus").onclick = () => {
  const pas = Number(document.getElementById("pas").value);
  if (!(pas > 0)) { atlas.avertir("Écris un nombre plus grand que zéro."); return; }
  n = suivant(n, pas);
  montrer();
};
document.getElementById("zero").onclick = () => { n = 0; montrer(); };
montrer();
</script>"""


def extract(text):
    """Page écrite par l'IA, ou ValueError avec une raison qu'elle peut comprendre."""
    text = re.sub(r"<think>.*?</think>", "", str(text or ""), flags=re.S)
    blocks = re.findall(r"```(?:html)?[^\n]*\n(.*?)(?:```|$)", text, re.S | re.I)
    page = max(blocks, key=len, default=text).strip()
    if "<" not in page:
        raise ValueError("Il manque le bloc ```html avec la page complète.")
    return page


def check(page):
    """Ce qui empêchera la page de marcher, ou ""."""
    low = page.lower()
    if len(page.encode()) > MAX_PAGE:
        return "La page est trop longue : fais plus simple."
    if "<script" not in low:
        return "Il manque le <script>."
    if low.count("<script") != low.count("</script>"):
        return "La page est coupée avant la fin : écris-la plus court, et termine par </script>."
    if re.search(r"<(?:script|link|img|iframe|audio|video|source)\b[^>]*(?:src|href)\s*=\s*[\"']?(?!data:|blob:|#)[^\s>\"']", page, re.I):
        return "La page charge un fichier ou une adresse à part : tout doit être écrit dans la page."
    if re.search(r"\b(?:fetch|XMLHttpRequest|WebSocket|importScripts)\s*\(|^\s*import\s", page, re.M):
        return "La page cherche à aller sur Internet ou à importer un fichier : c'est bloqué. Fais le calcul dans la page."
    if re.search(r"<script[^>]*type\s*=\s*[\"']?module", low):
        return "Écris un <script> classique, sans type=module."
    return ""


def names(page, goal):
    """(nom, à quoi ça sert), lus dans la page."""
    title = re.search(r"<title>\s*(.*?)\s*</title>", page, re.S | re.I)
    note = re.search(r"<!--\s*(.*?)\s*-->", page, re.S)
    clean = lambda t: " ".join(re.sub(r"<[^>]+>", " ", t).split())
    return (clean(title[1])[:60] if title else "") or clean(goal)[:60], clean(note[1])[:200] if note else ""


STYLE = """:root{--fond:#fff;--texte:#14272c;--carte:#f3f7f7;--trait:#c9d6d8;--accent:#0b7285;--sur:#fff}
:root.sombre{--fond:#12191c;--texte:#e6eef0;--carte:#1c272b;--trait:#3a4b50;--accent:#5cc8d8;--sur:#06262c}
*{box-sizing:border-box}html{color-scheme:light}html.sombre{color-scheme:dark}
body{margin:0;padding:20px;background:var(--fond);color:var(--texte);font:15px/1.5 'Segoe UI',Arial,sans-serif;overflow-wrap:anywhere}
h1{font-size:22px;margin:0 0 12px}h2{font-size:17px}label{display:block;margin:10px 0 4px}
input,select,textarea{font:inherit;color:inherit;background:var(--carte);border:1px solid var(--trait);border-radius:8px;padding:9px 11px;max-width:100%}
input[type=checkbox],input[type=radio]{padding:0}
button{font:inherit;font-weight:600;background:var(--accent);color:var(--sur);border:0;border-radius:8px;padding:10px 15px;min-height:42px;margin:6px 6px 6px 0;cursor:pointer}
button:disabled{opacity:.5}:focus-visible{outline:3px solid var(--accent);outline-offset:2px}table{border-collapse:collapse}td,th{border:1px solid var(--trait);padding:6px 10px}"""

# Le seul lien avec Atlas. « essai » : rien n'est gardé, et l'IA n'est pas vraiment interrogée.
BRIDGE = """(()=>{const C=__CONFIG__,D=C.donnees,attente=new Map(),fautes=[];let n=0;
const dire=m=>parent.postMessage({ajout:C.jeton,...m},"*"),faute=t=>{t=String(t||"erreur").slice(0,300);if(!fautes.includes(t)&&fautes.length<8)fautes.push(t)};
addEventListener("error",e=>{faute(e.message+(e.lineno?" (ligne "+e.lineno+")":""));if(!C.essai)dire({type:"erreur",texte:String(e.message).slice(0,300)})});
addEventListener("unhandledrejection",e=>faute(e.reason&&e.reason.message||e.reason));
const garder=()=>{if(!C.essai)dire({type:"ecrire",donnees:JSON.stringify(D)})};
window.atlas=Object.freeze({
 lire:(k,d=null)=>Object.hasOwn(D,k)?JSON.parse(JSON.stringify(D[k])):d,
 ecrire:(k,v)=>{D[String(k)]=v===undefined?null:JSON.parse(JSON.stringify(v));garder()},
 avertir:t=>{if(C.essai)alertes.push(String(t).slice(0,120));else dire({type:"avertir",texte:String(t).slice(0,300)})},
 demander:q=>C.essai?Promise.resolve("Réponse d'essai"):new Promise((ok,non)=>{attente.set(++n,[ok,non]);dire({type:"demander",n,texte:String(q).slice(0,8000)})})});
const S={getItem:k=>{const v=atlas.lire("_"+k);return v===null?null:String(v)},setItem:(k,v)=>atlas.ecrire("_"+k,String(v)),removeItem:k=>{delete D["_"+k];garder()},clear:()=>{for(const k in D)if(k[0]==="_")delete D[k];garder()}};
for(const k of ["localStorage","sessionStorage"])Object.defineProperty(window,k,{value:S});
window.alert=t=>atlas.avertir(t);window.confirm=()=>true;window.prompt=(t,d)=>d??null;
const attendre=window.setTimeout.bind(window),pause=ms=>new Promise(r=>attendre(r,ms));
let alertes=[],effets=0,saisie=false;const lus=new WeakSet(),suivis=new WeakSet();
if(C.essai){                                   // le temps passe plus vite, et chaque champ lu est noté
 for(const k of ["setTimeout","setInterval"]){const vrai=window[k].bind(window);window[k]=(f,ms,...a)=>vrai(f,Math.min(+ms||0,20),...a)}
 for(const [T,noms] of [[HTMLInputElement,["value","valueAsNumber","valueAsDate","files"]],[HTMLTextAreaElement,["value"]],[HTMLSelectElement,["value","selectedIndex","selectedOptions"]]])
  for(const k of noms){const d=Object.getOwnPropertyDescriptor(T.prototype,k);Object.defineProperty(T.prototype,k,{...d,get(){lus.add(this);return d.get.call(this)},set(v){if(!saisie)effets++;d.set.call(this,v)}})}
 const suivre=EventTarget.prototype.addEventListener;EventTarget.prototype.addEventListener=function(t,...a){if(t==="click"||t==="submit"||t==="pointerdown"||t==="mousedown")suivis.add(this);return suivre.call(this,t,...a)}}
const nom=b=>(b.textContent||b.value||b.id||"sans nom").trim().slice(0,40),etiquette=c=>c.id||c.name||c.placeholder||c.type;
function branche(b){if(b.form&&(b.form.onsubmit||suivis.has(b.form)))return true;for(let n=b;n;n=n.parentNode)if(n.onclick||suivis.has(n))return true;return false}
function remplir(c){
 saisie=true;
 if(c.tagName==="SELECT"){if(c.options.length>1)c.selectedIndex=1}
 else c.value={number:String(Math.min(Math.max(5,+c.min||5),+c.max||1e9)),range:c.max||"5",date:"2027-01-15",time:"08:30","datetime-local":"2027-01-15T08:30",month:"2027-01",week:"2027-W03",color:"#336699",email:"a@b.fr",url:"https://a.fr",tel:"0102030405"}[c.type]||"12";
 saisie=false;
 for(const t of ["input","change"])c.dispatchEvent(new Event(t,{bubbles:true}))}
async function appuyer(){for(const b of [...document.querySelectorAll("button")].slice(0,30))if(b.isConnected&&!b.disabled){b.click();await pause(25)}}
async function essai(){
 await pause(150);
 if(!document.body.innerText.trim()&&!document.querySelector("canvas,svg,input,button"))faute("La page est vide.");
 const champs=[...document.querySelectorAll("input,textarea,select")].filter(c=>!["hidden","button","submit","reset","file","checkbox","radio"].includes(c.type)).slice(0,30),boutons=[...document.querySelectorAll("button")].slice(0,30);
 for(const b of boutons)if(!branche(b))faute("Le bouton « "+nom(b)+" » n'est relié à rien.");
 new MutationObserver(()=>effets++).observe(document.body,{subtree:true,childList:true,characterData:true,attributes:true});
 const vivants=champs.filter(c=>!c.disabled&&!c.readOnly),premier=boutons.find(b=>!b.disabled),dessin=document.querySelector("canvas");
 for(const c of vivants)remplir(c);                 // comme la personne : elle remplit, puis appuie sur le premier bouton
 await pause(60);if(premier){premier.click();await pause(300)}
 if((vivants.length||premier)&&!effets&&!dessin)faute("Champs remplis, "+(premier?"le bouton « "+nom(premier)+" » ne change rien à l'écran":"rien ne change à l'écran")+(alertes.length?" : la page dit seulement « "+alertes[0]+" ».":"."));
 await appuyer();
 for(const c of vivants)if(c.isConnected&&c.tagName!=="SELECT")c.value="";
 await appuyer();await pause(150);                  // champs vides : aucune erreur permise
 for(const c of champs)if(!c.readOnly&&!c.disabled&&!lus.has(c)&&!/FormData/.test(document.documentElement.innerHTML.split("</head>")[1]||""))faute("Le champ « "+etiquette(c)+" » n'est jamais lu : le script ignore ce que la personne écrit dedans. Lis-le avec document.getElementById(...).value au moment du clic.");
 dire({type:"bilan",fautes,boutons:boutons.length})}
addEventListener("message",e=>{const m=e.data;if(e.source!==parent||!m||m.ajout!==C.jeton)return;
 if(m.type==="reponse"){const a=attente.get(m.n);attente.delete(m.n);if(a)m.erreur?a[1](Error(m.erreur)):a[0](m.texte)}
 if(m.type==="vivant")dire({type:"vivant"})});
if(C.essai)addEventListener("load",essai)})();"""


FREE = "<!doctype html><title>Essai</title><script>parent.postMessage('libre','*')</script>"      # servie à /ajout/libre : dit que le navigateur peut démarrer une page


def build(page, data, token, trial=False, dark=False):
    """Document complet servi dans le cadre."""
    config = json.dumps({"jeton": token, "essai": bool(trial), "donnees": data}, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", " ").replace("\u2029", " ")
    body = re.sub(r"<!doctype[^>]*>|</?(?:html|head|body)\b[^>]*>|<meta\b[^>]*>", "", page, flags=re.I)
    return (f'<!doctype html><html lang="fr"{" class=sombre" if dark else ""}><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>{STYLE}</style>'
            f"<script>{BRIDGE.replace('__CONFIG__', config)}</script></head><body>\n{body}\n</body></html>")


def mark(page):
    return hashlib.sha256(page.encode()).hexdigest()


class Ajouts:
    def __init__(self, path, share, model=lambda: "auto", activity=None, notify=lambda *a, **k: None):
        self.dir, self.share, self.model, self.activity, self.notify = Path(path) / "ajouts", share, model, activity, notify
        self.lock, self.cancel, self.thread = threading.RLock(), threading.Event(), None
        self.pages, self.asking, self.allowed = Artifacts(), threading.Lock(), lambda: True
        self.rows, self.trying = {}, {}
        for file in sorted(self.dir.glob("*/fiche.json")):
            try:
                row = json.loads(file.read_text(encoding="utf-8"))
                if row["id"] != file.parent.name or not re.fullmatch(r"[0-9a-f]{12}", row["id"]) or row["state"] not in STATES:
                    continue
                row["goal"], row["name"], row["created"], row["tries"], row["installed"], row["on"] = str(row["goal"]), str(row["name"]), float(row["created"]), int(row["tries"]), row["installed"] is True, row["on"] is True
            except (OSError, ValueError, KeyError, TypeError):
                continue
            self.rows[row["id"]] = row
            if row["state"] == "travail":
                self._set(row, "rate", "Coupé par la fermeture d'Atlas.")

    # ------------------------------------------------------------------ rangement
    def _save(self, row):
        secure_write(self.dir / row["id"] / "fiche.json", json.dumps(row, ensure_ascii=False).encode())

    def _set(self, row, state, said=""):
        row.update(state=state, said=str(said)[:500])
        self._save(row)

    def _file(self, row, name):
        return self.dir / row["id"] / name

    def _read(self, row, name):
        try:
            return self._file(row, name).read_text(encoding="utf-8")
        except OSError:
            return ""

    def _write(self, row, name, text):
        secure_write(self._file(row, name), text.encode())

    def _data(self, row):
        try:
            data = json.loads(self._read(row, "donnees.json"))
            return data if isinstance(data, dict) else {}
        except ValueError:
            return {}

    def get(self, rid):
        row = self.rows.get(str(rid))
        if not row:
            raise ValueError("Ajout inconnu.")
        return row

    def view(self):
        with self.lock:
            rows = sorted(self.rows.values(), key=lambda r: -r["created"])
            return {"rows": [{**r, "back": r["installed"] and self._file(r, "avant.html").is_file()} for r in rows], "tries": TRIES}

    def _say(self, text):
        if self.activity:
            self.activity.say("atlas", "Mes ajouts : " + text)

    # ------------------------------------------------------------------ travail de l'IA
    @property
    def running(self):
        return any(r["state"] == "travail" for r in list(self.rows.values()))

    def check(self):
        if self.cancel.is_set():
            raise Stopped()

    def halt(self):
        self.cancel.set()
        self.share.interrupt(self)

    def close(self):
        self.halt()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=5)

    def start(self, goal, rid=""):
        """Nouvelle fonction, ou changement d'un ajout (``rid``). La version installée sert jusqu'au clic de la personne."""
        goal = str(goal or "").strip()
        if not 5 <= len(goal) <= 2000:
            raise ValueError("Décris la fonction en 5 à 2 000 caractères.")
        if not self.allowed():
            raise ValueError("Mode indépendance stricte : cette fonction est coupée.")
        with self.lock:
            if self.running:
                raise ValueError("Atlas écrit déjà un ajout : attends sa fin, ou arrête-le.")
            if rid:
                row = self.get(rid)
                row.update(ask=goal, tries=0)
            else:
                if len(self.rows) >= MAX_COUNT:
                    raise ValueError("Trop d'ajouts : supprimes-en un d'abord.")
                row = {"id": secrets.token_hex(6), "goal": goal, "ask": "", "name": goal[:60], "about": "", "created": time.time(), "tries": 0, "installed": False, "on": False, "digest": "", "model": ""}
                self.rows[row["id"]] = row
            self._launch(row, "")
        self._say("écriture commencée.")
        return {**self.view(), "id": row["id"]}

    def _launch(self, row, problem):
        row["tries"] += 1
        self._set(row, "travail", "L'IA écrit la fonction…" if row["tries"] == 1 else f"Essai {row['tries']} sur {TRIES}, l'IA corrige : {problem}")
        self.cancel.clear()
        self.thread = threading.Thread(target=self._work, args=(row, problem), daemon=True)
        self.thread.start()

    def example(self, goal):
        """Ajout déjà installé qui ressemble le plus à la demande : sa page sert de modèle. Sinon, l'exemple livré."""
        from .memory import subject
        words, best = subject(goal), (0, None)
        for row in self.rows.values():
            if row["installed"]:
                score = len(words & subject(f"{row['name']} {row['about']} {row['goal']}"))
                size = self._file(row, "page.html").stat().st_size if self._file(row, "page.html").is_file() else 0
                if score > best[0] and 0 < size <= 6000:
                    best = (score, row)
        return self._read(best[1], "page.html") if best[1] else SAMPLE

    def _prompt(self, row, problem):
        draft, page = self._read(row, "brouillon.html"), self._read(row, "page.html")
        out = "FONCTION DEMANDÉE :\n" + row["goal"]
        if row["ask"]:
            out += "\n\nCHANGEMENT DEMANDÉ MAINTENANT :\n" + row["ask"]
        if problem and draft:
            out += f"\n\nTON ESSAI PRÉCÉDENT :\n```html\n{draft}\n```\nIL A RATÉ : {problem}\nCorrige la cause. Renvoie la page entière."
        elif row["ask"] and (page or draft):
            out += f"\n\nPAGE ACTUELLE, à garder sauf pour ce changement :\n```html\n{page or draft}\n```\nRenvoie la page entière."
        else:
            out += f"\n\nEXEMPLE D'UNE AUTRE FONCTION QUI MARCHE, pour la forme seulement :\n```html\n{self.example(row['goal'])}\n```"
        return out

    def _work(self, row, problem):
        try:
            system, user, model = RULES, self._prompt(row, problem), self.model()
            text = self.share.ask(self, system, user, predict=5000, ctx_max=16384, model=model, raw=True)
            row["model"] = str(getattr(getattr(self.share, "engine", None), "last_metrics", {}).get("model") or "")
            self.check()
            try:
                page = extract(text)
                problem = check(page)
            except ValueError as exc:
                page, problem = "", str(exc)
            with self.lock:
                if row["id"] not in self.rows:
                    return
                if page:
                    self._write(row, "brouillon.html", page)
                    row["digest"] = mark(page)
                    if not row["installed"]:
                        row["name"], row["about"] = names(page, row["goal"])
                if problem:
                    self._failed(row, problem)
                else:
                    self._set(row, "essai", "Atlas essaie la fonction…")
        except Stopped:
            self._end(row, "Arrêté.")
        except Exception as exc:
            self._end(row, str(exc) or type(exc).__name__)

    def _end(self, row, said):
        with self.lock:
            if row["id"] in self.rows:
                self._set(row, "rate", said)

    def _failed(self, row, problem):
        if row["tries"] < TRIES:
            self._launch(row, problem)
            return
        self._set(row, "rate", problem)
        self._say("fonction non réussie.")
        self.notify("Ajout non réussi", f"« {row['name']} » : {problem[:160]}", kind="programme")

    def report(self, rid, digest, problems):
        """Bilan de l'essai fait par l'écran. Un bilan en retard, ou d'une autre version, ne compte pas."""
        with self.lock:
            row = self.get(rid)
            if row["state"] == "essai" and digest == row["digest"]:
                problems = [str(p)[:300] for p in problems][:8] if isinstance(problems, list) else ["Bilan illisible."]
                if problems:
                    self._failed(row, " ; ".join(problems))
                else:
                    self._set(row, "pret", "Essai réussi. À toi de l'essayer.")
                    self._say("fonction prête à essayer.")
                    self.notify("Ajout prêt", f"« {row['name']} » attend ton essai.", kind="programme")
        return self.view()

    def stop(self, rid):
        with self.lock:
            row = self.get(rid)
            if row["state"] == "essai":
                self._set(row, "rate", "Arrêté.")
            elif row["state"] == "travail":
                self.halt()
        return self.view()

    # ------------------------------------------------------------------ servir un ajout
    def open(self, rid, draft=False, trial=False, dark=False):
        """Adresse à usage court d'un ajout. Un brouillon s'ouvre avec une copie des données : il ne peut pas les abîmer."""
        with self.lock:
            row = self.get(rid)
            page = self._read(row, "brouillon.html" if draft else "page.html")
            if not page or not draft and not (row["installed"] and row["on"]):
                raise ValueError("Cet ajout n'est pas en service.")
            if trial:
                # Une page qui bloque la fenêtre ne rend jamais son bilan : un deuxième essai de la même version veut dire cela.
                if row["state"] != "essai" or self.trying.get(row["id"], ("", 0))[0] == row["digest"] and time.monotonic() - self.trying[row["id"]][1] < 90:
                    raise ValueError("Un essai est déjà en cours.")
                if row.get("opened") == row["digest"]:
                    self._failed(row, "La page bloque la fenêtre : il y a une boucle sans fin.")
                    raise ValueError("L'essai d'avant n'a jamais fini.")
                row["opened"], self.trying[row["id"]] = row["digest"], (row["digest"], time.monotonic())
                self._save(row)
            token = secrets.token_urlsafe(12)
            url = "/ajout/" + self.pages.add_page(build(page, {} if trial else self._data(row), token, trial, dark))
            return {"url": url, "token": token, "digest": mark(page), "name": row["name"], "draft": bool(draft)}

    def write(self, rid, text):
        """Données gardées par un ajout en service."""
        with self.lock:
            row, text = self.get(rid), str(text)
            if not row["installed"] or not row["on"]:
                raise ValueError("Cet ajout n'est pas en service.")
            if len(text.encode()) > MAX_DATA:
                raise ValueError("Cet ajout veut garder trop de données (500 Ko au plus).")
            if not isinstance(json.loads(text), dict):
                raise ValueError("Données illisibles.")
            self._write(row, "donnees.json", text)
        return {"ok": True}

    def question(self, rid, text):
        """Question d'un ajout à l'IA locale, une à la fois. Il ne reçoit que la réponse : ni mémoire, ni discussions."""
        row, text = self.get(rid), str(text or "").strip()[:8000]
        if not text:
            raise ValueError("Question vide.")
        if not (row["installed"] and row["on"]) and row["state"] != "pret":
            raise ValueError("Cet ajout n'est pas en service.")
        if not self.allowed():
            raise ValueError("Mode indépendance stricte : l'IA est coupée.")
        if not self.asking.acquire(blocking=False):
            raise ValueError("Une question est déjà en cours.")
        try:
            job = Question()
            return {"text": self.share.ask(job, "Réponds en français, directement et brièvement.", text, predict=1000, raw=True) or ""}
        except Stopped:
            raise ValueError("L'IA est occupée depuis trop longtemps : recommence.") from None
        finally:
            self.asking.release()

    # ------------------------------------------------------------------ choix de la personne
    def install(self, rid, digest):
        with self.lock:
            row = self.get(rid)
            page = self._read(row, "brouillon.html")
            if row["state"] != "pret" or not page or not str(digest) == row["digest"] == mark(page):
                raise ValueError("Cette version n'est pas prête, ou elle a changé : essaie-la de nouveau.")
            old = self._read(row, "page.html")
            if old:
                self._write(row, "avant.html", old)
            self._write(row, "page.html", page)
            self._file(row, "brouillon.html").unlink(missing_ok=True)
            row["name"], row["about"] = names(page, row["goal"])
            row.update(installed=True, on=True, ask="")
            self._set(row, "")
        self._say(f"« {row['name']} » installé.")
        return self.view()

    def discard(self, rid):
        """Abandonne un changement. La version installée reste."""
        with self.lock:
            row = self.get(rid)
            if row["state"] == "travail":
                raise ValueError("Arrête d'abord l'écriture.")
            if not row["installed"]:
                return self.delete(rid)
            self._file(row, "brouillon.html").unlink(missing_ok=True)
            row["ask"] = ""
            self._set(row, "")
        return self.view()

    def switch(self, rid, on):
        with self.lock:
            row = self.get(rid)
            if not row["installed"]:
                raise ValueError("Installe d'abord cet ajout.")
            row["on"] = on is True
            self._save(row)
        return self.view()

    def back(self, rid):
        """Échange la version en service et celle d'avant."""
        with self.lock:
            row = self.get(rid)
            now, old = self._read(row, "page.html"), self._read(row, "avant.html")
            if not row["installed"] or not old:
                raise ValueError("Pas de version d'avant.")
            self._write(row, "avant.html", now)
            self._write(row, "page.html", old)
            row["name"], row["about"] = names(old, row["goal"])
            self._save(row)
        return self.view()

    def delete(self, rid):
        with self.lock:
            row = self.get(rid)
            if row["state"] == "travail":
                raise ValueError("Arrête d'abord l'écriture.")
            del self.rows[row["id"]]
            shutil.rmtree(self.dir / row["id"], ignore_errors=True)
        return self.view()

    # ------------------------------------------------------------------ discussion
    def offer(self, text):
        """Carte proposée dans la discussion : ouvrir un ajout, ou en créer un. None si la demande parle d'autre chose."""
        said = OPEN.match(plain(text).rstrip(" .?!"))
        if said:
            row = next((r for r in list(self.rows.values()) if r["installed"] and r["on"] and plain(r["name"]) == said[1]), None)
            if row:
                return {"open": row["id"], "name": row["name"]}
        return wanted(text) if self.allowed() else None


class Question:
    """Une question posée par un ajout : abandonnée si le moteur reste pris deux minutes."""
    message = ""

    def __init__(self):
        self.cancel, self.end = threading.Event(), time.monotonic() + 120

    def check(self):
        if self.cancel.is_set() or time.monotonic() > self.end:
            raise Stopped()
