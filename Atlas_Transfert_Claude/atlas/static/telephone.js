"use strict";
// Page du téléphone. Elle passe par la porte de telephone.py, qui n'accepte qu'une courte liste d'actions.
const $=id=>document.getElementById(id);
const el=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n};
const button=(label,fn,cls)=>{const b=el("button",cls,label);b.type="button";b.onclick=async()=>{b.disabled=true;try{await fn()}catch(e){say(e)}finally{b.disabled=false}};return b};
const say=e=>{$("error").textContent=e?e.message||String(e):""};
const when=t=>new Date(t*1000).toLocaleString("fr-FR",{day:"numeric",month:"short",hour:"2-digit",minute:"2-digit"});
const st={chat:0,busy:false,tab:"chat",seen:{},open:"",approval:""};
// Une lecture qui ne revient pas est abandonnée : Android garde parfois une connexion morte après une veille.
const WAIT=12000;
/** Le logo animé, copié de celui de l'accueil : « vite » quand Atlas travaille, « fige » quand rien n'avance. */
const logo=pace=>{const n=$("logo").cloneNode(true);n.removeAttribute("id");n.className="logo-anime "+pace;return n};
const waiting=(box,text)=>{if(!box.classList.contains("wait")){box.classList.add("wait");box.replaceChildren(logo("vite"),el("span"))}box.lastChild.textContent=text};
/** Tant que rien n'est affiché, le panneau d'accueil reste : la page n'est jamais vide. */
function boot(text){$("boot").hidden=!text;$("logo").className="logo-anime "+(text?"fige":"vite");if(text){$("boot-title").textContent="Atlas ne s'ouvre pas";$("boot-text").textContent=text;document.querySelector(".late").classList.add("now")}}
const broken=e=>{if($("app").hidden&&$("pair").hidden)boot("La page a rencontré une erreur : "+(e.message||e.reason?.message||"inconnue")+". Touche « Réessayer ».")};
addEventListener("error",broken);addEventListener("unhandledrejection",broken);
async function api(path,body){
  let r;
  try{r=await fetch(path,body===undefined?{signal:AbortSignal.timeout?.(WAIT)}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)})}catch{throw Error("Ton PC ne répond pas. Vérifie qu'il est allumé, qu'Atlas est ouvert et que Tailscale est actif sur ce téléphone.")}
  const d=await r.json().catch(()=>({}));
  if(r.status===401){pairing();throw Error(d.error||"Relie d'abord ce téléphone.")}
  if(!r.ok)throw Error(d.error||"Demande refusée.");
  return d;
}
function pairing(){boot("");$("app").hidden=true;$("pair").hidden=false}
/** Texte simple : seuls les blocs de code et le gras sont mis en forme. */
function write(box,text){
  String(text).split(/```[^\n]*\n([\s\S]*?)(?:```|$)/).forEach((part,i)=>{
    if(i%2){box.append(el("pre","",part));return}
    part.split(/\*\*([^*\n]+)\*\*/).forEach((x,j)=>{if(x)box.append(j%2?el("strong","",x):document.createTextNode(x))});
  });
}
const bottom=()=>{const m=$("messages");m.scrollTop=m.scrollHeight};
function bubble(m){const b=el("div","msg "+(m.role==="user"?"user":"atlas"));write(b,m.content);if(m.metadata?.ajout_offer)b.append(el("p","empty","La suite est sur ton PC, dans cette conversation."));if(m.metadata?.task_offer)b.append(el("p","empty","Le bouton « Programmer » est sur ton PC, dans cette conversation."));return b}
async function openChat(id){
  st.chat=Number(id)||0;const rows=st.chat?await api("/api/messages?id="+st.chat):[];
  $("messages").replaceChildren(...(rows.length?rows.map(bubble):[el("p","empty","Écris ta demande. C'est ton PC qui répond, avec ton IA.")]));bottom();
}
async function loadChats(){
  const rows=await api("/api/chats");$("chats").replaceChildren(new Option("Nouvelle conversation","0"),...rows.slice(0,60).map(c=>new Option(c.title,c.id)));
  $("chats").value=rows.some(c=>c.id===st.chat)?st.chat:"0";
}
function argumentsText(a){return Object.entries(a||{}).map(([k,v])=>k+" : "+(typeof v==="string"?v:JSON.stringify(v))).join("\n")}
async function live(box){
  while(st.busy){
    await new Promise(r=>setTimeout(r,900));if(!st.busy)break;
    try{
      const p=await api("/api/chat/partial");
      if(!st.busy)break;
      if(p.approval&&p.approval.id!==st.approval){
        st.approval=p.approval.id;const c=el("div","card ask"),bar=el("div","bar"),send=allow=>async()=>{await api("/api/chat/approve",{id:p.approval.id,allow});c.remove()};
        c.append(el("h2","","Atlas veut utiliser « "+p.approval.label+" »"),el("pre","",argumentsText(p.approval.arguments)));bar.append(button("Refuser",send(false),"second"),button("Autoriser une fois",send(true)));c.append(bar);$("messages").append(c);bottom();
      }else if(!p.approval)$("messages").querySelectorAll(".card.ask").forEach(c=>c.remove());
      const text=p.text||p.progress||"Atlas travaille…";if(box.dataset.t!==text){box.dataset.t=text;if(p.text){box.classList.remove("wait");box.replaceChildren();write(box,text)}else waiting(box,text);bottom()}
    }catch{}
  }
}
async function send(e){
  e.preventDefault();const message=$("message").value.trim();if(!message||st.busy)return;say("");
  const question=bubble({role:"user",content:message}),wait=el("div","msg atlas");waiting(wait,"Atlas travaille…");
  try{
    if(!st.chat){st.chat=(await api("/api/chats/new",{})).id;$("messages").replaceChildren()}
    st.busy=true;$("message").value="";$("send").hidden=true;$("stop").hidden=false;$("chats").disabled=$("new").disabled=true;$("messages").append(question,wait);bottom();live(wait);
    await api("/api/chat",{chat:st.chat,message,web_mode:$("web").checked?"on":"off"});
    st.busy=false;await openChat(st.chat);await loadChats();
  }catch(x){st.busy=false;question.remove();wait.remove();$("message").value=message;say(x)}
  finally{$("send").hidden=false;$("stop").hidden=true;$("chats").disabled=$("new").disabled=false}
}
/** Ne redessine que si quelque chose a changé, et jamais pendant que tu écris. */
function draw(id,key,nodes){
  const box=$(id);if(st.seen[id]===key)return;
  if(box.contains(document.activeElement)&&document.activeElement.value)return;
  st.seen[id]=key;box.replaceChildren(...nodes());
}
function workCard(r,full){
  const c=el("div","card"+(r.pending?" ask":"")),d=full||r,p=r.pending;c.append(el("h2","",r.goal),el("small","",r.label+" · "+when(r.created)));
  const refresh=async()=>{st.seen.work="";await loadWork()},act=(path,body)=>async()=>{await api("/api/plus/"+path,{id:r.id,...body});await refresh()};
  if(p){
    const bar=el("div","bar"),reply=more=>act("agent/reply",{pending:p.id,...more});
    if(p.kind==="plan"){c.append(el("p","",p.plan.map((x,i)=>(i+1)+". "+x).join("\n")));bar.append(button("Ne pas faire",reply({allow:false}),"second"),button("Valider le plan",reply({allow:true})))}
    else if(p.kind==="question"){const t=el("textarea");t.rows=2;t.setAttribute("aria-label","Ta réponse");c.append(el("p","",p.text),t);bar.append(button("Fais au mieux",reply({allow:false}),"second"),button("Répondre",()=>reply({allow:true,text:t.value})()))}
    else{c.append(el("p","",p.text),el("pre","",argumentsText(p.arguments)));bar.append(button("Refuser",reply({allow:false}),"second"),button("Autoriser cette fois",reply({allow:true})))}
    c.append(bar);
  }
  if(d.error)c.append(el("p","error",d.error));if(d.summary){const s=el("p");write(s,d.summary);c.append(s)}
  const bar=el("div","bar");
  if(["prevoit","en_cours","accord"].includes(r.state))bar.append(button("Arrêter",act("agent/stop",{}),"danger"));
  if(["termine","echec","arrete"].includes(r.state)&&r.verdict==null)bar.append(button("À revoir",act("agent/judge",{good:false}),"second"),button("Bon résultat",act("agent/judge",{good:true})));
  if(!full)bar.append(button("Détails",async()=>{st.open=r.id;await refresh()},"second"));
  else c.append(el("pre","",(full.steps||[]).slice(-30).map(s=>({faite:"✓",erreur:"⚠",refusee:"✗"}[s.state]||"…")+" "+s.tool.replaceAll("_"," ")+(s.target?" · "+s.target:"")).join("\n")||"Aucune action pour l'instant."));
  c.append(bar);return c;
}
async function loadWork(){
  const d=await api("/api/plus/agent"),full=st.open&&d.runs.some(r=>r.id===st.open)?await api("/api/plus/agent/run?id="+st.open):null;
  draw("work",JSON.stringify([d.runs.map(r=>({...r,updated:0})),full&&full.steps.length,full&&full.state]),()=>d.runs.length?d.runs.slice(0,20).map(r=>workCard(r,full&&full.id===r.id?full:null)):[el("p","empty","Aucun travail. Tu en confies un depuis le PC, dans « Confier un travail ».")]);
}
async function loadTasks(){
  const d=await api("/api/plus/taches");
  draw("tasks",JSON.stringify(d.tasks),()=>d.tasks.length?d.tasks.map(t=>{
    const c=el("div","card"),bar=el("div","bar"),h=t.history[0];c.append(el("h2","",t.name),el("small","",t.label+(t.enabled&&t.next?" · prochaine fois : "+when(t.next):" · en pause")));
    if(h?.summary){const s=el("p");write(s,h.summary);c.append(s)}bar.append(button("Lancer maintenant",async()=>{await api("/api/plus/taches/run",{id:t.id});show(t.remind?"tasks":"work")}));c.append(bar);return c;
  }):[el("p","empty","Aucune tâche programmée. Tu les crées depuis le PC.")]);
}
/** Le logo du calcul : il tourne vite quand le téléphone calcule, lentement quand il attend, et s'arrête en pause. */
const ENGINE={travaille:["Je calcule","pour ton PC"],"prêt":["Prêt à calculer","j'attends un travail de ton PC"],attend:["En pause",""],"coupé":["Connexion perdue","je réessaie"],"":["Connexion…",""]};
function engine(state,what){
  const on=!!power.worker,[title,text]=ENGINE[state]||ENGINE[""];$("engine").hidden=!on;$("power").classList.toggle("running",on);
  if(on&&$("engine").dataset.state!==(state||"connexion")){$("engine").dataset.state=state||"connexion";$("engine").querySelector(".logo-anime").className="logo-anime "+({travaille:"vite",attend:"fige","coupé":"fige"}[state]||"");$("engine-title").textContent=title;$("engine-text").textContent=text}
  if(on&&state==="travaille"&&what&&$("engine-text").textContent!==what)$("engine-text").textContent=what;
}
/** En haut de la page : relié ou non, et si ce téléphone calcule. */
function linked(ok){const t=$("link-state"),text=!ok?"Ton PC ne répond pas":power.busy?"Relié · calcule pour ton PC":power.worker?"Relié · prêt à calculer":"Relié · ne prête pas sa puissance";if(t.textContent!==text)t.textContent=text;t.classList.toggle("off",!ok);t.classList.toggle("on",ok&&!!power.worker)}
async function tick(){
  if(document.hidden)return;
  if($("app").hidden){if($("pair").hidden)start();return}
  try{
    const w=await api("/api/plus/avis?n=0"),n=w.waiting;stopped(w.paused);$("waiting").textContent=n;$("waiting").hidden=!n;linked(true);
    if(st.tab==="work")await loadWork();if(st.tab==="tasks")await loadTasks();if($("error").dataset.net){say("");delete $("error").dataset.net}
    await share();
  }catch(e){if(!$("app").hidden){linked(false);say(e);$("error").dataset.net="1"}}
}
function show(tab){
  st.tab=tab;for(const t of["chat","work","tasks","power"])$("tab-"+t).hidden=t!==tab;
  document.querySelectorAll("nav button").forEach(b=>b.dataset.tab===tab?b.setAttribute("aria-current","page"):b.removeAttribute("aria-current"));tick();
}
async function start(){
  if(st.starting)return;st.starting=true;
  try{await loadChats();boot("");$("pair").hidden=true;$("app").hidden=false;await openChat(st.chat);tick()}
  catch(e){if($("pair").hidden)$("app").hidden?boot(e.message+" Atlas réessaie tout seul."):say(e)}
  finally{st.starting=false}
}
// Prêter la puissance de ce téléphone au mini-datacenter
const power={worker:null,lock:null,battery:null,busy:false,starting:false};
// Le choix fait une fois sur ce téléphone : "1" prêter, "0" non. Rien d'écrit : la page le propose.
const keep={get(k){try{return localStorage.getItem(k)}catch{return null}},set(k,v){try{localStorage.setItem(k,v)}catch{}}};
/** À chaque passage : reprend le calcul si la personne l'a accepté, ou le lui propose. */
async function share(){
  if(power.starting)return;
  const d=await api("/calcul",{action:"etat"}),choice=keep.get("atlas-calcul");
  if(power.worker){offer("");if(!d.on)powerOff("Le mini-datacenter est arrêté sur ton PC. Ce téléphone reprendra tout seul.");return}
  if(d.on&&(choice==="1"||d.auto&&choice===null)){offer("");return powerStart()}      // v0.56.0 : relié, donc il prête sa puissance ; « Arrêter » reste le dernier mot
  offer(d.ask?"Ton PC demande la puissance de ce téléphone.":d.on&&choice===null?"Ce téléphone peut aussi calculer pour ton PC.":"");
}
function offer(text){if($("offer-text").textContent!==text)$("offer-text").textContent=text;$("offer").hidden=!text}
function battery(){const b=power.battery;return b?{present:true,percent:Math.round(b.level*100),plugged:b.charging}:{}}
function graphics(){try{const gl=document.createElement("canvas").getContext("webgl"),x=gl.getExtension("WEBGL_debug_renderer_info");return String(gl.getParameter(x?x.UNMASKED_RENDERER_WEBGL:gl.RENDERER))}catch{return""}}
/** Le navigateur sait-il faire tourner une petite IA ? Il faut plusieurs fils, un stockage à lui et assez de mémoire annoncée. */
function smart(){return self.crossOriginIsolated===true&&typeof SharedArrayBuffer==="function"&&!!navigator.storage?.getDirectory&&!!navigator.deviceMemory}
async function awake(){try{if(power.worker&&!document.hidden)power.lock=await navigator.wakeLock?.request("screen")}catch{}}
function powerState(text,progress){$("power-state").textContent=text;$("power-progress").hidden=progress===undefined;if(progress!==undefined)$("power-progress").value=progress}
function powerOff(text){power.worker?.postMessage({on:false});const w=power.worker;power.worker=null;power.busy=false;linked(true);setTimeout(()=>w?.terminate(),6000);power.lock?.release().catch(()=>{});power.lock=null;engine("");$("power-on").textContent="Commencer";powerState(text||"Arrêté.")}
function holdBack(){const b=power.battery;return $("power-charge").checked&&b&&!b.charging}
async function powerStart(){
  if(power.worker||power.starting)return;
  power.starting=true;
  try{
    const d=await api("/calcul",{action:"etat"});if(!d.on)return powerState("Le mini-datacenter est arrêté. Sur ton PC, ouvre « Mini-datacenter » et appuie sur « Démarrer » : ce téléphone commencera tout seul.");
    if(!power.battery&&navigator.getBattery){power.battery=await navigator.getBattery();for(const e of["chargingchange","levelchange"])power.battery.addEventListener(e,()=>{power.worker?.postMessage({power:battery()});if(power.worker&&holdBack())powerOff("Téléphone débranché : calcul arrêté.")})}
    if(holdBack())return powerState("Branche ce téléphone : il commencera tout seul. Ou décoche « Seulement pendant la charge ».");
    const w=power.worker=new Worker("/telephone-calcul.js");$("power-on").textContent="Arrêter";powerState("Connexion…");engine("");if(st.tab==="chat"&&!st.busy&&!$("message").value)show("power");   // jamais pendant qu'on écrit ou qu'Atlas répond
    w.onmessage=e=>{const m=e.data;if(power.worker!==w)return;power.busy=m.state==="travaille";linked(m.state!=="coupé");engine(m.state,m.what);if(m.state==="travaille")powerState(m.what||"Ce téléphone travaille pour ton PC.",m.progress);else powerState(m.state==="prêt"?"Prêt. "+(m.done?m.done+(m.done>1?" calculs faits.":" calcul fait."):"Ton PC lui enverra du travail quand il en aura."):m.state==="attend"?"En pause : "+m.why+".":m.why||m.state)};
    w.onerror=()=>powerOff("Le calcul s'est arrêté sur ce téléphone.");
    w.postMessage({on:true,power:battery(),info:{cores:navigator.hardwareConcurrency||1,ram:navigator.deviceMemory||0,gpu:graphics(),tablet:Math.min(screen.width,screen.height)>=600,ia:smart(),mobile:navigator.connection?.type==="cellular"||navigator.connection?.saveData===true,cpu:navigator.userAgentData?.platform||navigator.platform||""}});awake();
  }catch(e){powerState(e.message)}finally{power.starting=false}
}
$("power-on").onclick=()=>{say("");if(power.worker){keep.set("atlas-calcul","0");return powerOff()}keep.set("atlas-calcul","1");return powerStart()};
$("offer-yes").onclick=()=>{keep.set("atlas-calcul","1");offer("");show("power");return powerStart()};
$("offer-no").onclick=()=>{keep.set("atlas-calcul","0");offer("");api("/calcul",{action:"non"}).catch(say)};
$("power-charge").checked=keep.get("atlas-charge")==="1";
$("power-charge").onchange=()=>{keep.set("atlas-charge",$("power-charge").checked?"1":"0");if(power.worker&&holdBack())powerOff("Téléphone débranché : calcul arrêté.")};
document.addEventListener("visibilitychange",awake);
$("engine").prepend(logo(""));document.querySelector("meta[name=theme-color]").content=getComputedStyle(document.querySelector("header")).backgroundColor;
$("pair-form").onsubmit=async e=>{
  e.preventDefault();$("pair-error").textContent="";
  try{await api("/relier",{code:$("code").value,name:$("device").value});$("code").value="";await start()}catch(x){$("pair-error").textContent=x.message}
};
$("send-form").onsubmit=send;$("stop").onclick=()=>api("/api/chat/stop",{}).catch(say);
$("message").onkeydown=e=>{if(e.key==="Enter"&&(e.ctrlKey||e.metaKey))send(e)};
$("chats").onchange=()=>openChat($("chats").value).catch(say);$("new").onclick=()=>{$("chats").value="0";openChat(0).catch(say);$("message").focus()};
function stopped(on){const b=$("stop-all");st.paused=!!on;b.textContent=on?"Reprendre":"Tout arrêter";b.className=on?"":"danger";b.title=on?"Relance ce que « Tout arrêter » avait coupé, sans Extrême":"Coupe tout ce qu'Atlas est en train de faire, jusqu'à « Reprendre »"}
$("stop-all").onclick=async()=>{if(!st.paused&&!confirm("Arrêter tout ce qu'Atlas est en train de faire ? Rien n'est effacé, et rien ne repart avant « Reprendre »."))return;try{await api(st.paused?"/api/resume-all":"/api/stop-all",{});say("");tick()}catch(e){say(e)}};
document.querySelectorAll("nav button").forEach(b=>{b.onclick=()=>show(b.dataset.tab)});document.addEventListener("visibilitychange",tick);setInterval(tick,4000);
const scanned=location.hash.match(/^#(\d{8})$/);if(scanned){$("code").value=scanned[1];history.replaceState(null,"","/")}
if(scanned)pairing();else start();
