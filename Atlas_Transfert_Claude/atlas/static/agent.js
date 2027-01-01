"use strict";
// Agent, tâches programmées, accès, réflexes, téléphone, partage et packs. Utilise les outils de app.js ($, el, button, api…).
const plus=(path,body)=>api("/api/plus/"+path,body);
const when=t=>new Date(t*1000).toLocaleString("fr-FR",{day:"numeric",month:"short",hour:"2-digit",minute:"2-digit"});
const DAY_NAMES=["Lundi","Mardi","Mercredi","Jeudi","Vendredi","Samedi","Dimanche"];
const plural=(n,one,many)=>n+" "+(n>1?many||one+"s":one);
/** Lance une action et affiche son erreur dans la fenêtre, sans boîte de dialogue. */
async function attempt(target,work,btn){
  const out=$(target);out.textContent="";out.classList.remove("warning-text");if(btn)btn.disabled=true;
  try{return await work()}catch(e){out.textContent=e.message;out.classList.add("warning-text");return null}finally{if(btn)btn.disabled=false}
}
function choices(target,rows,chosen){
  const box=$(target);box.replaceChildren();
  for(const r of rows){
    const l=el("label","memory-toggle"),c=el("input");c.type="checkbox";c.value=r.id;c.checked=chosen.includes(r.id)&&!r.off;c.disabled=!!r.off;if(r.off)l.title=r.off;
    const t=el("span","",r.label);if(r.off)t.append(el("small","",r.off));l.append(c,t);box.append(l);
  }
}
const chosen=target=>[...$(target).querySelectorAll("input:checked")].map(c=>c.value);
function noteItem(title,small,...buttons){
  const row=el("div","note-item"),t=el("div");t.append(el("strong","",title));if(small)t.append(el("small","",small));row.append(t,...buttons);return row;
}

// --- Avis d'Atlas : une petite carte dans la fenêtre, en plus de la notification Windows.
const news={last:null,busy:false};
function toast(row){
  const t=el("div","toast");t.append(el("strong","",row.title),el("p","",row.text));
  const bar=el("div","button-row"),shut=()=>t.remove();
  const go=row.run?()=>agentPanel.show(row.run):row.kind==="reflexe"?()=>$("reflex-open").click():row.kind==="conscience"?()=>$("activity-open").click():row.task&&row.kind==="tache"?()=>$("tasks-open").click():null;
  if(go)bar.append(button("Voir",()=>{shut();document.querySelectorAll("dialog[open]").forEach(d=>d.close());go()},"primary"));
  bar.append(button(go?"Plus tard":"J'ai compris",shut,"secondary"));t.append(bar);$("toasts").append(t);
  if($("toasts").matches(":popover-open"))$("toasts").hidePopover();$("toasts").showPopover();   // au-dessus d'une fenêtre ouverte
  while($("toasts").children.length>4)$("toasts").firstChild.remove();
  if(row.kind==="fin")setTimeout(shut,30000);
}
async function pollNews(){
  if(news.busy)return;news.busy=true;
  try{
    const r=await plus("avis?n="+(news.last??0));
    if(news.last!==null&&r.last<news.last)news.last=0;     // Atlas a redémarré
    // L'accord demandé par le chat a déjà sa carte dans la conversation.
    else{if(news.last!==null)r.rows.filter(x=>x.kind!=="accord"||x.run).forEach(toast);news.last=r.last}
    $("agent-count").textContent=r.waiting;$("agent-count").classList.toggle("hidden",!r.waiting);
  }catch{}finally{news.busy=false}
}
pollNews();setInterval(pollNews,4000);

document.querySelectorAll("[data-pick]").forEach(b=>b.addEventListener("click",async()=>{
  b.disabled=true;try{const r=await plus("outils/dossier",{});if(r.path)$(b.dataset.pick).value=r.path}catch(e){dialogError(e)}finally{b.disabled=false}
}));
/** Agents actifs, à choisir pour un travail ou une tâche. */
const helpers={rows:[]};
async function loadHelpers(target,keep){
  const s=$(target);keep=keep??s.value;
  helpers.rows=(await api("/api/skills?kind=agent&filter=enabled&limit=200")).items;
  const mine=el("optgroup"),others=el("optgroup");mine.label="Mes agents";others.label="Agents fournis";
  for(const a of helpers.rows){const o=new Option(a.name,a.id);o.title=a.description;(a.origin==="user"?mine:others).append(o)}
  const gone=keep&&!helpers.rows.some(a=>a.id===keep);
  s.replaceChildren(new Option("Atlas, avec tes skills utiles",""),...[mine,others].filter(g=>g.children.length));
  if(gone)s.append(new Option("Agent éteint ou supprimé",keep));s.value=keep;
}
/** Droits proposés : ce qui n'est pas prêt, ou refusé à l'agent choisi, est grisé avec la raison. */
async function rightsList(groups,helper="",far=null){
  if(far){const no="Ne se confie pas à distance.",off={commandes:no,connecteurs:no,google:no,google_ecrire:no,pc:far.logiciels?"":"À activer sur « "+far.nom+" », dans son « Accès d'Atlas »."};return Object.entries(groups).map(([id,label])=>({id,label,off:off[id]||""}))}
  const limit=helpers.rows.find(a=>a.id===helper)?.droits;
  const o=await plus("outils"),google=o.google.connected;
  const off={google:google?"":"Relie Google dans « Accès d'Atlas ».",google_ecrire:google&&o.google.services.some(s=>s.write)?"":"À permettre dans « Accès d'Atlas ».",
    navigateur:o.browser.ready&&o.browser.sites.length?"":"À installer dans « Accès d'Atlas », avec au moins un site.",pc:o.pc.ready&&o.pc.on&&(o.pc.all||o.pc.apps.length)?"":"À activer dans « Accès d'Atlas »."};
  return Object.entries(groups).map(([id,label])=>({id,label,off:limit&&!limit.includes(id)?"Cet agent n'a pas ce droit.":off[id]||""}));
}

// --- Avant et après d'un fichier
function diffView(files){
  const box=el("div","diff-files");
  if(!files.length)box.append(el("p","hint","Aucun changement."));
  files.forEach((f,i)=>{
    const d=el("details","diff-file"),s=el("summary","",f.state+" · "+(f.from!==f.path?f.from+" vers ":"")+f.path+" ");
    s.append(el("span","diff-more","+"+f.more),document.createTextNode(" "),el("span","diff-less","−"+f.less));d.append(s);
    const fill=()=>{if(d.querySelector("pre"))return;const pre=el("pre","diff-text");for(const line of f.text.split("\n"))pre.append(el("span",line[0]==="+"?"more":line[0]==="-"?"less":line.startsWith("@@")?"place":"",line+"\n"));d.append(pre)};
    d.addEventListener("toggle",()=>{if(d.open)fill()});if(files.length<4&&i<3){d.open=true;fill()}box.append(d);
  });
  return box;
}

// --- Confier un travail
const agentPanel=(()=>{
  const PILL={termine:"tested",echec:"warn",accord:"off",arrete:"off",interrompu:"off",prevoit:"loaded",en_cours:"loaded"};
  const OPS={cree:"Créé",ecrit:"Écrit",modifie:"Modifié",deplace:"Déplacé",supprime:"Supprimé",dossier:"Dossier créé"};
  let data=null,open="",seen="",timer=null,ready=false;
  const act=(path,body)=>async()=>{try{await plus(path,body);await load(true)}catch(e){dialogError(e)}};
  const drafts={},diffs={};      // texte en cours d'écriture, et avant / après déjà chargés, gardés quand la liste se redessine
  function pendingCard(d){
    const p=d.pending,card=el("div","approval-card"),bar=el("div","approval-actions");
    const send=(more)=>act("agent/reply",{id:d.id,pending:p.id,...more});
    if(p.kind==="plan"){
      card.append(el("strong","","Voici son plan. Tu peux le corriger, une étape par ligne."));
      const ta=el("textarea");ta.rows=Math.max(3,p.plan.length+1);ta.value=p.plan.join("\n");ta.setAttribute("aria-label","Plan");card.append(ta);
      if(d.risky)card.append(el("p","hint","Atlas te montre ce plan parce qu'un travail proche avait été à revoir."));
      bar.append(button("Ne pas faire",send({allow:false}),"secondary"),button("Valider et commencer",()=>send({allow:true,plan:ta.value})(),"primary"));
    }else if(p.kind==="question"){
      card.append(el("strong","",p.text));const ta=el("textarea");ta.rows=2;ta.setAttribute("aria-label","Ta réponse");card.append(ta);
      bar.append(button("Fais au mieux",send({allow:false}),"secondary"),button("Répondre",()=>send({allow:true,text:ta.value})(),"primary"));
    }else{
      card.append(el("strong","",p.label),el("p","",p.text));if(p.why)card.append(el("p","hint","Sa raison : "+p.why));
      card.append(el("pre","",p.tool==="lancer_commande"?p.arguments.commande:Object.entries(p.arguments||{}).map(([k,v])=>k+" : "+(typeof v==="string"?v:JSON.stringify(v))).join("\n")||"tous les fichiers changés"));
      const why=el("input");why.placeholder="Pourquoi tu refuses (facultatif)";why.setAttribute("aria-label","Pourquoi tu refuses");why.maxLength=500;card.append(why);
      bar.append(button("Refuser",()=>send({allow:false,text:why.value})(),"secondary"));
      if(p.key){const b=button("Autoriser pour tout ce travail",send({allow:true,always:true}),"secondary");b.title="Seulement cette action exacte, et seulement dans ce travail";bar.append(b)}
      bar.append(button("Autoriser cette fois",send({allow:true}),"primary"));
    }
    card.append(bar);return card;
  }
  function stepLine(s){
    const d=el("details","agent-step"+(s.state==="faite"?"":" "+s.state)),mark={faite:"✓",lancee:"…",refusee:"✗",erreur:"⚠",prevue:"○"}[s.state]||"•";
    d.append(el("summary","",mark+" "+s.tool.replaceAll("_"," ")+(s.target?" · "+s.target:"")+(s.why?" · "+s.why:"")));
    const args=Object.entries(s.arguments||{}).map(([k,v])=>k+" : "+(typeof v==="string"?v:JSON.stringify(v))).join("\n");
    d.append(el("pre","",(args?args+"\n\n":"")+(s.result||"En cours…")));return d;
  }
  /** La suite de la conversation : une précision pendant le travail, une nouvelle demande après. */
  function follow(d,live){
    const box=el("form","agent-follow"),ta=el("textarea"),b=el("button","primary",live?"Ajouter":"Envoyer");
    ta.rows=2;ta.maxLength=4000;ta.value=drafts[d.id]||"";ta.placeholder=live?"Une précision pendant qu'il travaille":"Continue la conversation : « Maintenant, ajoute… »";ta.setAttribute("aria-label","Ta demande suivante");
    b.title=live?"Atlas lit ta précision avant sa prochaine action":"Atlas reprend ce travail avec ta nouvelle demande, dans le même dossier";
    ta.oninput=()=>{drafts[d.id]=ta.value};ta.onkeydown=e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();box.requestSubmit()}};
    box.onsubmit=async e=>{e.preventDefault();if(!ta.value.trim())return;b.disabled=true;try{await plus("agent/tell",{id:d.id,text:ta.value});delete drafts[d.id];ta.value="";await load(true)}catch(x){b.disabled=false;dialogError(x)}};
    box.append(ta,b);return box;
  }
  function verdict(d){
    const box=el("div","agent-verdict");
    if(d.verdict!==null&&d.verdict!==undefined){box.append(el("p","hint","Ton avis : "+(d.verdict?"bon résultat":"à revoir")+(d.note?" · "+d.note:"")+"."));return box}
    const note=el("input");note.placeholder="Une remarque pour la prochaine fois (facultatif)";note.maxLength=1000;note.setAttribute("aria-label","Remarque");
    const send=good=>()=>act("agent/judge",{id:d.id,good,note:note.value})();
    const good=button("Bon résultat",send(true),"primary"),bad=button("À revoir",send(false),"secondary");
    good.title="Atlas garde cette façon de faire pour un travail proche";bad.title="Atlas garde ta remarque pour ne pas refaire la même erreur";
    const bar=el("div","button-row");bar.append(good,bad);box.append(note,bar);return box;
  }
  function detail(d){
    const box=el("div","agent-detail"),live=["prevoit","en_cours","accord"].includes(d.state);
    if(d.pending)box.append(pendingCard(d));
    if(d.blank)box.append(el("p","hint","À blanc : aucun fichier n'est changé. Les actions prévues ont un rond dans le journal."));
    if(d.cut?.length)box.append(el("p","hint warning-text",plural(d.cut.length,"protection coupée","protections coupées")+" pour ce travail seulement."));
    if(d.skills?.length)box.append(el("p","hint","Méthodes suivies : "+d.skills.join(", ")+"."));
    if(d.error)box.append(el("p","hint warning-text",d.error));
    if(d.talk?.length>1||d.talk?.[0]?.who==="toi"){
      const c=el("div","agent-talk");for(const t of d.talk.slice(d.summary?0:undefined,d.summary?-1:undefined)){const m=el("div",t.who==="toi"?"mine":"");m.append(el("small","",t.who==="toi"?"Toi":"Atlas"));const x=el("div","message-text md");if(t.who==="toi")x.textContent=t.text;else renderText(x,t.text);m.append(x);c.append(m)}
      if(c.children.length)box.append(c);
    }
    if(d.summary){const t=el("div","message-text md");renderText(t,d.summary);box.append(t,el("p","hint",d.verified?"Contrôlé : le journal montre que chaque partie du but est faite.":"Le contrôle n'a pas pu tout confirmer : vérifie le résultat."))}
    if(!d.undone)box.append(follow(d,live));
    if(d.plan?.length){const now=[...d.steps].reverse().find(s=>s.etape)?.etape,ol=el("ol","agent-plan");d.plan.forEach((p,i)=>ol.append(el("li",live&&Number(now)===i+1?"now":"",p)));box.append(el("h4","","Plan"),ol)}
    if(d.steps.length){const j=el("details","agent-log");j.open=live;j.append(el("summary","","Journal ("+plural(d.steps.length,"action")+")"),...d.steps.slice(-60).map(stepLine));box.append(j)}
    const ops=d.ops.filter(o=>o.op!=="dossier");
    if(ops.length){
      const c=el("details","agent-diff"),key=d.id+":"+d.ops.length;c.append(el("summary","","Avant et après ("+plural(ops.length,"changement")+")"));
      const fill=async()=>{if(c.querySelector(".diff-files"))return;try{diffs[key]=diffs[key]||(await plus("agent/diff?id="+d.id)).files;if(!c.querySelector(".diff-files"))c.append(diffView(diffs[key]))}catch(e){c.append(el("p","hint warning-text",e.message))}};
      c.addEventListener("toggle",()=>{if(c.open)fill()});box.append(c);
      const j=el("details");j.append(el("summary","","Liste des changements"),el("pre","",ops.map(o=>(OPS[o.op]||o.op)+" : "+o.path+(o.to?" vers "+o.to:"")+(o.by?" (par une commande)":"")).join("\n")));box.append(j);
    }
    if(d.undone)box.append(el("p","hint",plural(d.undone.undone,"changement annulé","changements annulés")+"."+(d.undone.kept.length?" Laissés tels quels, car tu les as modifiés depuis : "+d.undone.kept.join(", ")+".":"")));
    if(["termine","echec","arrete"].includes(d.state))box.append(verdict(d));
    if(d.programme&&!live&&ops.length&&!d.undone)box.append(el("p","hint","C'est la copie du programme d'Atlas. Pour la tester, l'essayer et l'installer : « Le programme d'Atlas », plus haut."));
    const bar=el("div","button-row");
    if(live)bar.append(button("Arrêter",act("agent/stop",{id:d.id}),"secondary danger"));
    if(["interrompu","arrete","echec"].includes(d.state)&&!d.undone)bar.append(button("Reprendre",act("agent/resume",{id:d.id}),"secondary"));
    if(!live&&d.ops.length)bar.append(button("Annuler les changements",()=>{if(confirm("Remettre le dossier comme avant ce travail ? Un fichier que tu as modifié depuis ne sera pas touché."))act("agent/undo",{id:d.id})()},"secondary"));
    if(!live){
      bar.append(button("Programmer",()=>openTasks({goal:d.goal,folder:d.folder,rights:d.rights,agent:d.agent?.id}),"secondary"));
      bar.append(button("Effacer",()=>{if(confirm("Effacer ce travail et les copies qui servent à l'annuler ? Les fichiers produits restent."))act("agent/delete",{id:d.id})()},"secondary danger"));
    }
    box.append(bar);return box;
  }
  async function load(force=false){
    const d=await plus("agent"),full=open&&d.runs.some(r=>r.id===open)?await plus("agent/run?id="+open):null;
    const key=JSON.stringify([d.runs.map(r=>[r.id,r.state,r.count,r.verdict]),full&&{...full,updated:0},open]);data=d;
    if(!force&&key===seen)return;
    if(!force&&$("agent-runs").contains(document.activeElement)&&/^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName)&&document.activeElement.value)return;   // ne jamais effacer ce que tu écris
    seen=key;const list=$("agent-runs"),opened=[...list.querySelectorAll("details[open]>summary")].map(s=>s.textContent.replace(/\d+/g,""));
    list.replaceChildren(...(d.runs.length?d.runs.map(r=>{
      const card=el("div","agent-run"),head=button("",()=>{open=open===r.id?"":r.id;load(true).catch(dialogError)},"agent-head");head.setAttribute("aria-expanded",open===r.id);
      const t=el("span");t.append(el("strong","",r.goal),el("small","",when(r.created)+(r.folder?" · "+r.folder:"")+(r.count?" · "+plural(r.count,"action"):"")+(r.agent?" · agent "+r.agent.name:"")+(String(r.source).startsWith("tache:")?" · tâche programmée":"")));
      head.append(t,el("span","pill "+(PILL[r.state]||""),r.label));card.append(head);if(full&&r.id===open)card.append(detail(full));return card;
    }):[el("p","hint","Aucun travail pour l'instant. Commence par un but court, avec un dossier de quelques fichiers.")]));
    list.querySelectorAll("details>summary").forEach(s=>{if(opened.includes(s.textContent.replace(/\d+/g,"")))s.parentElement.open=true});
    methods(d);
  }
  function methods(d){
    $("agent-methods-panel").classList.toggle("hidden",!d.methods.length);
    $("agent-skills").replaceChildren(...d.skills.map(s=>noteItem(s.goal,"Réussi "+s.times+" fois de la même façon.",button("En faire un skill",async()=>{try{await plus("agent/method/skill",{id:s.id});await load(true);showNotice("Atlas rédige le skill. Tu le valides dans « Skills & agents ».")}catch(e){dialogError(e)}},"primary"))));
    $("agent-methods").replaceChildren(...d.methods.map(m=>noteItem(m.goal,(m.good?"Réussi":"À revoir")+" · "+when(m.at)+(m.note?" · "+m.note:""),button("Oublier",act("agent/method/delete",{id:m.id}),"secondary"))));
  }
  async function start(){
    clearInterval(timer);timer=setInterval(()=>{if(!$("agent-dialog").open){clearInterval(timer);return}load().catch(()=>{})},1500);
    await load(true);const c=data.config;
    $("agent-max-steps").value=c.max_steps;$("agent-max-minutes").value=c.max_minutes;$("agent-ask-write").checked=c.ask_write;$("agent-resume").checked=c.resume;$("agent-plan").checked=c.plan;
    await loadHelpers("agent-helper");await rights(ready?undefined:data.defaults);ready=true;
    await programPanel.load(true).catch(()=>{});
  }
  let wanted=[];         // cases cochées par la personne, retrouvées quand elle change d'agent
  async function rights(first){
    const boxes=[...$("agent-rights").querySelectorAll("input:not(:disabled)")];
    if(first)wanted=[...first];else wanted=[...wanted.filter(r=>!boxes.some(b=>b.value===r)),...boxes.filter(b=>b.checked).map(b=>b.value)];
    choices("agent-rights",await rightsList(data.groups,$("agent-helper").value,distance.far()),wanted);
  }
  $("agent-helper").onchange=()=>rights().catch(dialogError);
  async function show(id){if(id)open=id;$("agent-dialog").open||$("agent-dialog").showModal();try{await start()}catch(e){dialogError(e)}}
  $("agent-open").onclick=()=>show("");
  $("agent-form").addEventListener("submit",async e=>{
    e.preventDefault();const b=e.submitter;
    if(distance.where()){if(await attempt("agent-feedback",distance.send,b))$("agent-goal").value="";return}
    const r=await attempt("agent-feedback",()=>plus("agent/start",{goal:$("agent-goal").value,folder:$("agent-folder").value,rights:chosen("agent-rights"),agent:$("agent-helper").value,plan:$("agent-plan").checked,blank:$("agent-blank").checked,cut:accesPc.cut()}),b);
    if(r){accesPc.reset();$("agent-blank").checked=false;open=r.id;$("agent-goal").value="";await load(true);$("agent-runs").scrollIntoView({behavior:"smooth"})}
  });
  for(const[id,key]of[["agent-max-steps","max_steps"],["agent-max-minutes","max_minutes"],["agent-ask-write","ask_write"],["agent-resume","resume"]])
    $(id).addEventListener("change",()=>attempt("agent-feedback",()=>plus("agent/config",{[key]:$(id).type==="checkbox"?$(id).checked:Number($(id).value)})));
  /** Ouvre la fenêtre avec cet agent déjà choisi. */
  async function use(id){await show("");$("agent-helper").value=id;await rights().catch(dialogError);$("agent-goal").focus()}
  /** Prépare le formulaire pour coder dans ce dossier. */
  async function code(folder,placeholder){$("agent-folder").value=folder;$("agent-helper").value="";await rights(["dossier","ecriture","commandes","code"]);$("agent-goal").placeholder=placeholder;$("agent-goal").focus();$("agent-form").scrollIntoView({behavior:"smooth"})}
  return {show,use,code,rights,groups:async()=>(await plus("agent"))};
})();

// --- Le programme d'Atlas : une copie de travail, testée puis installée par la personne
const programPanel=(()=>{
  const STATE={attente:["Au prochain démarrage","loaded"],applique:["En service","tested"],retire:["Pas en service","off"],melange:["Remplacé en partie","off"],illisible:["Illisible","warn"]};
  let data=null,seen="",timer=null,shown="",asking="";const diffs={};
  const act=(path,body)=>async()=>{await attempt("program-feedback",async()=>{data=await plus("programme/"+path,body);draw()})};
  async function toggle(id,key){
    if(shown===id){shown="";return draw()}
    await attempt("program-feedback",async()=>{diffs[key]=diffs[key]||(await plus("programme/diff?id="+id)).files;shown=id;draw()});
  }
  const line=(id,key)=>shown===id&&diffs[key]?[diffView(diffs[key])]:[];
  function copyCard(c){
    const card=el("div","program-copy"),bar=el("div","button-row"),busy=data.job.active;
    card.append(el("strong","",c.path));if(c.why)card.append(el("p","hint","But : "+c.why));
    if(!c.exists){card.append(el("p","hint warning-text","Ce dossier a disparu."),button("Retirer de la liste",act("forget",{id:c.id}),"secondary"));return card}
    const t=c.tested,fact=[c.count?plural(c.count,"fichier changé","fichiers changés"):"Identique au programme en service",t?(t.current?"":"avant le dernier changement : ")+t.text:"pas encore testée"];
    card.append(el("p","hint",fact.join(" · ")));
    const mine=busy&&data.job.id===c.id;
    if(mine)card.append(el("p","",data.job.text||"Tests en cours…"));
    if(t&&!t.ok&&t.detail){const d=el("details");d.append(el("summary","","Détail de l'échec"),el("pre","",t.detail));card.append(d)}
    const work=button("Donner du travail à Atlas",()=>agentPanel.code(c.path,"Ex. Ajoute un bouton pour effacer le texte de ma question"),c.count?"secondary":"primary");work.title="Remplit le formulaire du haut avec cette copie et les droits utiles";bar.append(work);
    if(c.count){const key=c.digest;bar.append(button(shown===c.id?"Cacher les changements":"Voir les changements",()=>toggle(c.id,key),"secondary"))}
    if(mine)bar.append(button("Arrêter les tests",act("stop",{}),"secondary danger"));
    else if(c.count){const b=button("Tester",act("test",{id:c.id}),t?.current&&t.ok?"secondary":"primary");b.title="Démarre la copie, puis lance tous ses tests : plusieurs minutes";b.disabled=busy;bar.append(b)}
    if(data.trial?.id===c.id)bar.append(button("Fermer l'essai",act("try/stop",{}),"secondary"));
    else if(c.count){const b=button("Essayer",act("try",{id:c.id}),"secondary");b.title="Ouvre la copie dans ton navigateur, avec des données vides. Atlas reste ouvert";b.disabled=busy;bar.append(b)}
    if(c.outdated){const b=button("Reporter dans une copie neuve",act("renew",{id:c.id}),"primary");b.title="Copie le programme actuel et y remet tes changements";bar.append(b)}
    if(c.count){const b=button("Installer…",()=>{asking=asking===c.id?"":c.id;if(asking&&shown!==c.id)toggle(c.id,c.digest);else draw()},c.block?"secondary":"primary");b.disabled=!!c.block||busy;b.title=c.block||"Relis les changements, puis confirme";bar.append(b)}
    bar.append(button("Retirer de la liste",()=>{if(confirm("Retirer cette copie de la liste ? Son dossier reste sur ton PC."))act("forget",{id:c.id})()},"secondary danger"));
    card.append(bar);if(c.count&&c.block&&!mine)card.append(el("p","hint",c.block));
    card.append(...line(c.id,c.digest));
    if(asking===c.id&&!c.block){
      const ask=el("div","approval-card"),b2=el("div","approval-actions");
      ask.append(el("strong","","Installer ces changements dans ton Atlas ?"),el("p","","Relis les lignes ci-dessus. Atlas les pose à son prochain démarrage, après une sauvegarde. Si la version modifiée ne démarre pas, il remet l'ancienne tout seul."));
      b2.append(button("Pas maintenant",()=>{asking="";draw()},"secondary"),button("Installer au prochain démarrage",async()=>{asking="";await act("install",{id:c.id,digest:c.digest})()},"primary"));ask.append(b2);card.append(ask);
    }
    return card;
  }
  function changeRow(c){
    const [label,pill]=STATE[c.state]||[c.state,""],box=el("div","program-change"),row=noteItem(c.title,when(c.at)+" · "+plural(c.files.length,"fichier")+" · "+c.tests,el("span","pill "+pill,label));
    row.append(button(shown===c.id?"Cacher":"Voir",()=>toggle(c.id,c.id),"secondary"));
    if(c.state==="applique"||c.state==="melange"&&c.applied){const b=button("Retirer",()=>{if(confirm("Préparer une copie d'Atlas sans ce changement ? Elle est testée, puis tu choisis de l'installer."))act("withdraw",{id:c.id})()},"secondary danger");bar(b)}
    if(c.state==="retire"){bar(button("Remettre",act("reapply",{id:c.id}),"secondary"));bar(button("Oublier",()=>{if(confirm("Effacer ce changement de la liste ? Il ne pourra plus être remis."))act("delete",{id:c.id})()},"secondary danger"))}
    function bar(b){row.append(b)}
    box.append(row,...line(c.id,c.id));return box;
  }
  function draw(){
    const box=$("program-body"),open=[...box.querySelectorAll("details[open]>summary")].map(s=>s.textContent),wait=data.pending?.sha256;
    box.replaceChildren();
    if(wait){
      const card=el("div","approval-card"),b=el("div","approval-actions");
      card.append(el("strong","","Prêt pour le prochain démarrage : "+data.pending.title),el("p","","Ferme Atlas, puis rouvre-le."));b.append(button("Annuler l'installation",act("cancel",{}),"secondary"));card.append(b);box.append(card);
    }
    if(!data.copies.length){box.append(el("p","","Atlas copie son programme dans tes Documents. Il travaille dans cette copie, jamais dans l'Atlas que tu utilises."),button("Créer la copie de travail",act("create",{}),"primary"))}
    box.append(...data.copies.map(copyCard));
    if(data.copies.length)box.append(button("Faire une autre copie",act("create",{}),"link-button"));
    if(data.repairs.length){const words={travail:["Atlas cherche","loaded"],tests:["Tests en cours","loaded"],"prête":["À relire","tested"],"ratée":["Pas réussie","off"]};
      box.append(el("h4","","Corrections préparées depuis les journaux"),...data.repairs.slice(0,8).map(r=>{const row=noteItem(r.title,when(r.at)+(r.said?" · "+r.said:""),el("span","pill "+words[r.state][1],words[r.state][0]));row.append(button("Voir le travail",()=>agentPanel.show(r.run),"secondary"));return row}))}
    if(data.changes.length)box.append(el("h4","","Changements installés"),...data.changes.map(changeRow));
    if(data.official&&!wait){const b=button("Revenir à la version officielle",()=>{if(confirm("Remettre la version officielle d'Atlas au prochain démarrage ? Tes discussions et tes données ne changent pas, et tes changements restent dans la liste."))act("official",{})()},"secondary danger");box.append(b)}
    if(data.job.error)box.append(el("p","hint warning-text",data.job.error));
    box.querySelectorAll("details>summary").forEach(s=>{if(open.includes(s.textContent))s.parentElement.open=true});
    $("program-state").textContent=data.job.active?"Tests en cours":wait?"Prêt à installer":data.custom?.at?"Version modifiée":"Version officielle";$("program-state").className="pill"+(data.job.active||wait?" loaded":data.custom?.at?" tested":" off");
  }
  async function load(force=false){
    if(!force&&!$("program-panel").open)return;
    data=await plus("programme");const key=JSON.stringify(data);if(!force&&key===seen)return;seen=key;draw();
  }
  $("program-panel").addEventListener("toggle",()=>{clearInterval(timer);if(!$("program-panel").open)return;load(true).catch(dialogError);timer=setInterval(()=>{if(!$("agent-dialog").open){clearInterval(timer);$("program-panel").open=false;return}load().catch(()=>{})},2500)});
  /** Ouvre directement cette partie. */
  async function show(){await agentPanel.show("");$("program-panel").open=true;$("program-panel").scrollIntoView({behavior:"smooth"})}
  return {load,show};
})();

// --- Tâches programmées
const taskPanel=(()=>{
  let editing="",timer=null,seen="";
  choices("task-days",DAY_NAMES.map((label,id)=>({id:String(id),label})),["0","1","2","3","4"]);
  function fields(){
    const k=$("task-kind").value;document.querySelectorAll("#task-form [data-when]").forEach(n=>n.classList.toggle("hidden",!n.dataset.when.split(" ").includes(k)));
    $("task-work").classList.toggle("hidden",$("task-remind").checked);
  }
  let groups={},wanted=[];
  async function rights(g,first){
    if(g)groups=g;const boxes=[...$("task-rights").querySelectorAll("input:not(:disabled)")];
    wanted=first?[...first]:[...wanted.filter(r=>!boxes.some(b=>b.value===r)),...boxes.filter(b=>b.checked).map(b=>b.value)];
    choices("task-rights",await rightsList(groups,$("task-helper").value),wanted);
  }
  $("task-helper").onchange=()=>rights().catch(dialogError);
  async function fill(t={}){
    const d=await agentPanel.groups();editing=t.id||"";
    $("task-goal").value=t.goal||"";$("task-name").value=t.name||"";$("task-kind").value=t.kind||"jour";$("task-time").value=t.time||"08:00";$("task-every").value=t.every||4;
    $("task-at").value=typeof t.at==="number"?(t.at?new Date(t.at*1000-new Date().getTimezoneOffset()*60000).toISOString().slice(0,16):""):t.at||"";
    $("task-folder").value=t.folder||"";$("task-remind").checked=!!t.remind;$("task-catch").checked=t.catch_up!==false;
    const days=(t.days?.length?t.days:[0,1,2,3,4]).map(String);$("task-days").querySelectorAll("input").forEach(c=>{c.checked=days.includes(c.value)});
    await loadHelpers("task-helper",t.agent||"");await rights(d.groups,t.rights||d.defaults.filter(r=>r!=="google"&&r!=="navigateur"));
    $("task-heading").textContent=editing?"Modifier la tâche":"Nouvelle tâche";$("task-save").textContent=editing?"Enregistrer":"Programmer";$("task-cancel").classList.toggle("hidden",!editing);$("task-feedback").textContent="";fields();
  }
  const act=(path,body)=>async()=>{try{await plus(path,body);await load(true)}catch(e){dialogError(e);await load(true).catch(()=>{})}};
  function history(t){
    const d=el("details");d.append(el("summary","","Les dernières fois ("+t.history.length+")"));
    for(const h of t.history){
      const text=when(h.at)+" · "+(h.reminded?"rappel envoyé":h.error||(h.gone?"travail effacé":({termine:"terminé",echec:"échec",arrete:"arrêté",interrompu:"interrompu",accord:"t'attend"}[h.state]||"en cours")+(h.summary?" · "+h.summary.replaceAll("**","").slice(0,140):"")));
      d.append(noteItem(text,"",...(h.run&&!h.gone?[button("Voir",()=>{$("tasks-dialog").close();agentPanel.show(h.run)},"secondary")]:[])));
    }
    return d;
  }
  async function load(force=false){
    const d=await plus("taches"),key=JSON.stringify(d);if(!force&&key===seen)return;
    const opened=[...$("tasks-list").querySelectorAll(".task-card")].filter(c=>c.querySelector("details[open]")).map(c=>c.dataset.id);seen=key;
    $("tasks-suggestions").classList.toggle("hidden",!d.suggestions.length);
    $("tasks-ideas").replaceChildren(...d.suggestions.map(s=>noteItem(s.goal,"Confié "+s.times+" fois, souvent vers "+s.time+".",button("Préparer",()=>edit({goal:s.goal,folder:s.folder,time:s.time}),"primary"))));
    $("tasks-list").replaceChildren(...(d.tasks.length?d.tasks.map(t=>{
      const card=el("div","task-card");card.dataset.id=t.id;const head=el("div","task-head"),tx=el("div"),on=el("label","memory-toggle"),c=el("input");
      tx.append(el("strong","",t.name),el("small","",t.label+(t.enabled&&t.next?" · prochaine fois : "+when(t.next):" · en pause")+(t.remind?" · simple rappel":"")));
      c.type="checkbox";c.checked=t.enabled;c.addEventListener("change",()=>act("taches/enable",{id:t.id,on:c.checked})());on.append(c,document.createTextNode(" Active"));
      head.append(tx,on,button("Lancer",act("taches/run",{id:t.id}),"secondary"),button("Modifier",()=>edit(t),"secondary"),button("Supprimer",()=>{if(confirm("Supprimer la tâche « "+t.name+" » ?"))act("taches/delete",{id:t.id})()},"secondary danger"));card.append(head);
      if(t.advice)card.append(noteItem("À "+t.time+", ton PC est souvent éteint.","La tâche part plutôt vers "+t.advice+".",button("Passer à "+t.advice,act("taches/save",{...t,time:t.advice}),"secondary")));
      if(t.remarks.length){const r=el("details");r.append(el("summary","","Tes remarques, suivies à chaque fois ("+t.remarks.length+")"),...t.remarks.map((x,index)=>noteItem(x,"",button("Oublier",act("taches/remark/delete",{id:t.id,index}),"secondary"))));card.append(r)}
      if(t.history.length)card.append(history(t));if(opened.includes(t.id))card.querySelectorAll("details").forEach(x=>{x.open=true});return card;
    }):[el("p","hint","Aucune tâche. Tu peux aussi l'écrire dans le chat : « Chaque lundi à 9 h, résume les nouvelles de mon secteur ».")]));
  }
  async function edit(t){await fill(t);$("task-form").scrollIntoView({behavior:"smooth"});$("task-goal").focus({preventScroll:true})}
  $("task-kind").onchange=fields;$("task-remind").onchange=fields;$("task-cancel").onclick=()=>fill();
  $("task-form").addEventListener("submit",async e=>{
    e.preventDefault();const k=$("task-kind").value;
    const r=await attempt("task-feedback",()=>plus("taches/save",{id:editing,goal:$("task-goal").value,name:$("task-name").value,kind:k,time:$("task-time").value,every:Number($("task-every").value),at:$("task-at").value,days:chosen("task-days").map(Number),
      folder:$("task-folder").value,rights:chosen("task-rights"),agent:$("task-helper").value,remind:$("task-remind").checked,catch_up:$("task-catch").checked}),$("task-save"));
    if(r){await fill();await load(true);$("tasks-dialog").querySelector(".dialog-body").scrollTo({top:0,behavior:"smooth"})}
  });
  async function show(t){
    document.querySelectorAll("dialog[open]").forEach(d=>d.close());$("tasks-dialog").showModal();
    try{await load(true);if(t)await edit(t);else if(!editing)await fill()}catch(e){dialogError(e)}
    clearInterval(timer);timer=setInterval(()=>{if(!$("tasks-dialog").open){clearInterval(timer);return}load().catch(()=>{})},4000);
  }
  $("tasks-open").onclick=()=>show();
  return {show};
})();
function openTasks(t){taskPanel.show(t)}

// --- Sujet d'une réponse : ta correction est la leçon d'un réflexe.
let subjectList=null;
function subjectLine(msg,r){
  const p=el("p","meta subject-line",r.domain==="general"?"Sujet : général":"Sujet reconnu"+(r.learned?" par un réflexe d'Atlas":"")+" : "+r.label+" · IA : "+r.why);
  if(!msg.id||state.chat<0)return p;
  const b=button("Corriger",async()=>{
    try{
      subjectList=subjectList||(await plus("reflexes")).subjects;
      const s=el("select");s.setAttribute("aria-label","Vrai sujet de la question");s.append(new Option("Le vrai sujet est…",""),...subjectList.map(x=>new Option(x.label,x.id)));b.replaceWith(s);s.focus();
      s.onchange=async()=>{if(!s.value)return;try{const d=await plus("reflexes/subject",{chat:state.chat,message:msg.id,subject:s.value});s.replaceWith(el("span","","Noté : "+d.label+"."))}catch(e){popError(e)}};
    }catch(e){popError(e)}
  },"link-button");b.title="Atlas apprend de ta correction, sur ce PC";p.append(" ",b);return p;
}

// --- Accès : Google, navigateur, logiciels du PC
(()=>{
  let timer=null,seen="";
  const act=(path,body)=>async()=>{await attempt("access-feedback",async()=>{await plus(path,body);await load(true)})};
  /** Un logiciel autorisé. « Jeu » lui ouvre les touches tenues et la partie suivie image par image. */
  function app(a){
    const l=el("label","memory-toggle"),c=el("input");c.type="checkbox";c.checked=a.game;l.append(c,el("span","","Jeu"));l.title="Atlas peut tenir des touches et jouer tout seul dans ce logiciel";
    c.onchange=()=>{if(c.checked&&!confirm("Marquer « "+a.name+" » comme un jeu ?\n\nBeaucoup de jeux en ligne interdisent les robots et peuvent bannir ton compte, même sans tricher. Lis leurs règles avant. Atlas ne se cache pas et ne contourne aucune protection contre la triche.")){c.checked=false;return}act("pc/game",{key:a.key,on:c.checked})()};
    return noteItem(a.name,a.key,l,button("Retirer",act("pc/remove",{key:a.key}),"secondary"));
  }
  async function load(force=false){
    const d=await plus("outils"),key=JSON.stringify(d);if(!force&&key===seen)return;seen=key;
    const g=d.google,pill=(id,on,yes,no)=>{$(id).textContent=on?yes:no;$(id).classList.toggle("off",!on)};
    pill("google-state",g.connected,"Relié","Non relié");$("google-app").classList.toggle("hidden",g.app);
    $("google-text").textContent=g.connected?"Relié"+(g.account?" à "+g.account:"")+". Permis : "+g.services.filter(s=>s.read).map(s=>s.name+(s.write?" (lire et écrire)":" (lire)")).join(", ")+".":g.app?"Ta clé est prête. Choisis les services, puis connecte-toi.":"À faire une seule fois, en dix minutes environ. Ensuite, Atlas lit tes mails, ton agenda et tes fichiers quand tu le demandes.";
    choices("google-services",g.services.map(s=>({id:s.id,label:s.name})),g.connected?g.services.filter(s=>s.read).map(s=>s.id):g.services.map(s=>s.id));
    $("google-services").classList.toggle("hidden",!g.app);$("google-write").parentElement.classList.toggle("hidden",!g.app);if(g.connected)$("google-write").checked=g.services.some(s=>s.write);
    $("google-connect").classList.toggle("hidden",!g.app);$("google-connect").textContent=g.connected?"Changer les accès":"Se connecter à Google";$("google-disconnect").classList.toggle("hidden",!g.connected);
    $("google-feedback").textContent=g.waiting?"Termine la connexion dans la page de Google.":g.error||"";
    const busy=d.job.active;
    pill("browser-state",d.browser.ready,"Prêt","Non installé");$("browser-install").classList.toggle("hidden",d.browser.ready);$("browser-install").disabled=busy;
    $("sites-list").replaceChildren(...(d.browser.sites.length?d.browser.sites.map(s=>noteItem(s,"",button("Retirer",act("sites/delete",{site:s}),"secondary"))):[el("p","hint","Aucun site autorisé.")]));
    pill("pc-state",d.pc.ready&&d.pc.on,"Permis",d.pc.ready?"Coupé":"Non installé");$("pc-install").classList.toggle("hidden",d.pc.ready||!d.pc.windows);$("pc-install").disabled=busy;
    $("pc-on").checked=d.pc.on;$("pc-on").disabled=!d.pc.ready;
    for(const [id,k] of [["pc-all","all"],["pc-eyes","eyes"]]){$(id).checked=d.pc[k];$(id).disabled=!d.pc.ready}
    $("pc-seer").textContent=d.pc.eyes?(d.pc.seer?"IA qui regarde : "+d.pc.seer+". L'image reste sur ce PC.":"Il manque une IA qui voit les images : ajoute-en une dans le « Catalogue IA »."):"Pour les logiciels qui ne se lisent pas autrement, et les jeux. L'image reste sur ce PC.";
    $("pc-list").replaceChildren(...(d.pc.apps.length?d.pc.apps.map(app):[el("p","hint",d.pc.windows?d.pc.all?"Aucun logiciel ajouté à part.":"Aucun logiciel autorisé.":"Le contrôle des logiciels n'existe que sous Windows.")]));
    if(busy)$("access-feedback").textContent="Installation en cours…";else if(d.job.done||d.job.error)$("access-feedback").textContent=d.job.done||d.job.error;
  }
  $("access-open").onclick=async()=>{$("access-dialog").showModal();try{await load(true)}catch(e){dialogError(e)}clearInterval(timer);timer=setInterval(()=>{if(!$("access-dialog").open){clearInterval(timer);return}load().catch(()=>{})},2000)};
  $("google-file").onchange=async()=>{const f=$("google-file").files[0];$("google-file").value="";if(!f)return;await attempt("google-feedback",async()=>{if(f.size>20000)throw Error("Ce n'est pas le fichier JSON d'un client Google.");await plus("google/app",{client:await f.text()});await load(true)})};
  $("google-connect").onclick=()=>attempt("google-feedback",async()=>{await plus("google/connect",{services:chosen("google-services"),write:$("google-write").checked});await load(true)});
  $("google-disconnect").onclick=()=>{if(confirm("Couper l'accès d'Atlas à Google ?"))act("google/disconnect",{})()};
  $("browser-install").onclick=act("outils/install",{what:"navigateur"});$("pc-install").onclick=act("outils/install",{what:"pc"});
  $("site-form").addEventListener("submit",e=>{e.preventDefault();attempt("access-feedback",async()=>{await plus("sites/add",{site:$("site-name").value});$("site-name").value="";await load(true)})});
  $("pc-all").onchange=()=>{if($("pc-all").checked&&!confirm("Permettre à Atlas d'utiliser tous tes logiciels ?\n\nIl demandera toujours avant de payer, d'envoyer, de publier ou de supprimer. Échap, tenue une demi-seconde, arrête tout.")){$("pc-all").checked=false;return}act("pc/choose",{what:"all",on:$("pc-all").checked})()};
  $("pc-eyes").onchange=()=>act("pc/choose",{what:"eyes",on:$("pc-eyes").checked})();
  $("pc-on").onchange=()=>act("pc/switch",{on:$("pc-on").checked})();
  let apps=null;
  $("pc-app").addEventListener("focus",async()=>{
    if(apps)return;apps=[];
    try{apps=(await plus("pc/logiciels")).apps;$("pc-app").replaceChildren(new Option(apps.length?"Choisis un logiciel":"Aucun logiciel trouvé",""),...apps.map((a,i)=>new Option(a.name,i)))}catch(e){apps=null}
  });
  $("pc-form").addEventListener("submit",e=>{e.preventDefault();const a=$("pc-app").value!==""&&apps?.[$("pc-app").value];if(a)act("pc/add",{exe:a.exe,name:a.name})()});
})();

// --- Réflexes
(()=>{
  const STATE={récolte:"Récolte des exemples","à l'essai":"À l'essai, en silence",prêt:"Prêt : à toi de dire",actif:"En service",éteint:"Éteint dans « Créations d'Atlas »"};
  let timer=null,seen="";
  const act=(path,body)=>async()=>{try{await plus(path,body);await load(true)}catch(e){dialogError(e)}};
  async function load(force=false){
    const d=await plus("reflexes"),ready=d.tasks.filter(t=>t.ready).length;$("reflex-count").textContent=ready;$("reflex-count").classList.toggle("hidden",!ready);
    const key=JSON.stringify(d);if(!force&&key===seen)return;seen=key;
    $("reflex-learn").checked=d.learn;$("reflex-auto").checked=d.auto;$("reflex-auto").disabled=!d.learn;$("reflex-state").textContent=d.busy?"Atlas entraîne un réseau en ce moment.":"Atlas entraîne ces réseaux quand le PC est libre. Ils tournent sur le processeur, en quelques secondes.";
    $("reflex-list").replaceChildren(...d.tasks.map(t=>{
      const card=el("section","panel"),head=el("div","panel-heading"),bar=el("div","button-row");
      head.append(el("h3","",t.name),el("span","pill"+(t.state==="actif"?" tested":t.state==="prêt"?" loaded":" off"),STATE[t.state]||t.state));card.append(head,el("p","hint","Pour apprendre : "+t.how));
      const p=el("progress");p.max=Math.max(1,t.examples+t.needed);p.value=t.examples;p.setAttribute("aria-label","Exemples récoltés");
      card.append(p,el("p","",plural(t.examples,"exemple")+(t.needed?", encore "+t.needed+" avant le prochain essai.":".")+(t.state==="à l'essai"?" Essai sur "+t.trial+" cas réels sur "+t.trial_size+".":"")));
      if(t.score[2])card.append(el("p","","Sur "+plural(t.score[2],"cas récent","cas récents")+" : le réseau a eu juste "+t.score[0]+" fois, "+t.usual+" "+t.score[1]+" fois."));
      if(t.links?.length)card.append(el("p","","Relié à : "+t.links.join(", ")+". Il écoute aussi sa réponse."));
      if(t.ready)bar.append(button("Mettre en service",act("reflexes/adopt",{task:t.id}),"primary"),button("Ne pas le garder",act("reflexes/refuse",{task:t.id}),"secondary"));
      if(t.version&&t.state!=="éteint")bar.append(button("Revenir en arrière",act("reflexes/revert",{task:t.id}),"secondary"));
      if(t.examples||t.version)bar.append(button("Tout oublier",()=>{if(confirm("Effacer les exemples et les réseaux de « "+t.name+" » ?"))act("reflexes/forget",{task:t.id})()},"secondary danger"));
      card.append(bar);
      if(t.history.length){const h=el("details");h.append(el("summary","","Son histoire"),...t.history.map(x=>el("p","hint",when(x.at)+" · "+x.event+(x.text?" · "+x.text:""))));card.append(h)}
      return card;
    }));
  }
  // v0.81.0 : routes créées par Atlas (routes.py).
  const ROUTE={active:"En service",essai:"À l'essai",coupée:"Coupée",annulée:"Annulée"},sec=v=>v.toLocaleString("fr-FR",{maximumFractionDigits:v<10?1:0})+" s";let paths="";
  const route=(path,body)=>async()=>{try{drawRoutes(await plus("routes/"+path,body))}catch(e){dialogError(e)}};
  function drawRoutes(d){
    const key=JSON.stringify(d);if(key===paths)return;paths=key;const used=d.routes.filter(r=>r.state==="active").length;
    $("routes-on").checked=d.on;$("routes-count").textContent=used?plural(used,"en service","en service"):"Aucune";$("routes-count").className="pill"+(used?" tested":" off");
    $("routes-text").textContent=!d.on?"Éteint : Atlas répond par ses chemins habituels et ne mesure plus de route.":d.answers?"Durée habituelle de chaque étape, sur "+plural(d.answers,"réponse")+" :":"Pose quelques questions : Atlas chronomètre d'abord ses réponses.";
    const most=Math.max(...d.stages.map(s=>s.seconds),.1);
    $("routes-stages").replaceChildren(...d.stages.map(s=>{const p=el("p"),bar=el("progress");bar.max=most;bar.value=s.seconds;bar.setAttribute("aria-label",s.name);p.append(s.name+" : "+sec(s.seconds)+" ",bar);return p}));
    $("routes-list").replaceChildren(...d.routes.map(r=>{
      const card=el("section","panel"),head=el("div","panel-heading");head.append(el("h3","",r.name),el("span","pill"+(r.state==="active"?" tested":r.state==="essai"?" loaded":" off"),ROUTE[r.state]));
      card.append(head,el("p","hint",r.shape+(r.label?" · "+r.label:"")),el("p","",r.does));
      if(r.state==="essai")card.append(el("p","","Comparaison : "+Math.min(...r.tries)+" sur "+r.need+" de chaque côté."));
      if(r.won!=null&&r.won>0)card.append(el("p","","Gagne environ "+sec(r.won)+" sur "+sec(r.usual)+"."));
      if(r.why&&r.state!=="essai")card.append(el("p","hint",r.why));
      if(r.uses)card.append(el("p","hint","Utilisée "+plural(r.uses,"fois","fois")+"."));
      if(r.state!=="annulée"){const bar=el("div","button-row");bar.append(button(r.state==="coupée"?"Rallumer":"Couper",route("switch",{id:r.id}),"secondary"));card.append(bar)}
      return card;
    }));
  }
  const loadRoutes=async()=>drawRoutes(await plus("routes"));
  $("routes-on").onchange=()=>route("config",{on:$("routes-on").checked})();
  $("routes-forget").onclick=()=>{if(confirm("Effacer les durées mesurées et toutes les routes d'Atlas ? Tes discussions ne changent pas."))route("forget",{})()};
  // La personne commence à écrire : l'IA peut déjà se charger. Une fois par message, seulement si une route le permet.
  let asked=0;$("prompt").addEventListener("input",()=>{
    if(state.busy||$("prompt").value.trim().length<8||Date.now()-asked<60000)return;asked=Date.now();
    plus("routes/prepare",{chat:state.chat||0,text:$("prompt").value.slice(0,2000),model:$("model").value,num_ctx:Number($("num-ctx").value),level:uncensored.level}).catch(()=>{});
  });
  $("reflex-open").onclick=async()=>{$("reflex-dialog").showModal();try{await load(true);await loadRoutes()}catch(e){dialogError(e)}clearInterval(timer);timer=setInterval(()=>{if(!$("reflex-dialog").open){clearInterval(timer);return}load().catch(()=>{});loadRoutes().catch(()=>{})},4000)};
  $("reflex-learn").onchange=()=>act("reflexes/config",{learn:$("reflex-learn").checked})();$("reflex-auto").onchange=()=>act("reflexes/config",{auto:$("reflex-auto").checked})();
  load().catch(()=>{});setInterval(()=>{if(!$("reflex-dialog").open)load().catch(()=>{})},300000);
})();

// --- Téléphone
(()=>{
  let timer=null,left=null,known=null,wanted=false;
  function qrCode(rows){
    const n=rows.length,svg=svgEl("svg",{viewBox:`-4 -4 ${n+8} ${n+8}`,class:"phone-qr",role:"img","aria-label":"Code à photographier avec le téléphone","shape-rendering":"crispEdges"});svg.append(svgEl("rect",{x:-4,y:-4,width:n+8,height:n+8,fill:"#fff"}));
    let path="";rows.forEach((r,y)=>[...r].forEach((v,x)=>{if(Number(v))path+=`M${x} ${y}h1v1h-1z`}));svg.append(svgEl("path",{d:path,fill:"#000"}));return svg;
  }
  let core={};
  /** Dit pour chaque téléphone s'il est connecté, et s'il calcule ou sert seulement de télécommande. */
  function state(x){
    const n=core["tel-"+x.id],seen="Relié le "+when(x.created)+" · vu le "+when(n?.seen||x.seen);if(!n)return seen;
    return n.state==="absent"?"Pas connecté en ce moment : la page d'Atlas est fermée ou en veille. "+seen:n.label+(n.work?" : "+n.work:n.state==="telecommande"?". Ton PC fait tout le travail":"")+".";
  }
  function view(d){
    $("phone-state").textContent=d.running?"Ouvert":"Coupé";$("phone-state").classList.toggle("off",!d.running);
    $("phone-on").classList.toggle("hidden",d.running);$("phone-code").classList.toggle("hidden",!d.running);$("phone-off").classList.toggle("hidden",!d.on);
    $("phone-text").textContent=d.error||(d.running?"Adresse, visible de tes seuls appareils : "+d.url:d.installed?"Tailscale est installé sur ce PC.":"Tailscale n'est pas encore installé sur ce PC.");
    $("phone-link").classList.toggle("hidden",!d.link);if(d.link)$("phone-link").href=d.link;
    if(wanted&&d.running){wanted=false;setTimeout(()=>$("phone-code").click())}
    const fresh=known&&d.devices.find(x=>!known.includes(x.id));known=d.devices.map(x=>x.id);
    if(fresh)$("phone-done").textContent="« "+fresh.name+" » est relié. Tu peux ranger le code.";
    if(!d.code){$("phone-pair").classList.add("hidden");clearInterval(left)}
    $("phone-devices").replaceChildren(...(d.devices.length?d.devices.map(x=>noteItem(x.name,state(x),button("Retirer",act("telephone/forget",{id:x.id}),"secondary danger"))):[el("p","hint","Aucun téléphone relié.")]),
      ...Object.values(core).filter(n=>n.state==="a_relier").map(n=>noteItem(n.name,n.system+(n.online?", dans ton compte Tailscale, mais pas encore relié à Atlas.":". Tailscale est coupé sur cet appareil : ouvre l'application Tailscale et allume l'interrupteur, même sur le même Wi-Fi.")+(!n.online?"":d.running?" Appuie sur « Relier un téléphone ».":" Appuie d'abord sur « Connecter mon téléphone »."))));
  }
  const act=(path,body)=>async()=>{$("phone-text").textContent="Un instant…";try{view(await plus(path,body))}catch(e){$("phone-text").textContent=e.message}};
  $("phone-on").onclick=()=>{wanted=true;act("telephone/on",{})()};$("phone-off").onclick=()=>{wanted=false;act("telephone/off",{})()};
  $("phone-code").onclick=async()=>{
    try{
      const d=await plus("telephone/code",{});view(d);const box=$("phone-pair"),count=el("p","hint");box.classList.remove("hidden");
      const how=el("ol","steps");$("phone-done").textContent="";
      how.append(el("li","","Sur le téléphone, ouvre Tailscale et vérifie qu'il est allumé."),el("li","","Vise ce dessin avec l'appareil photo, puis touche l'adresse qui s'affiche. La page d'Atlas s'ouvre."),el("li","","Appuie sur « Relier ». C'est fini."));
      box.replaceChildren(...(d.qr?[qrCode(d.qr)]:[]),how,el("p","","Sans appareil photo : écris cette adresse en entier dans le navigateur du téléphone,"),el("code","phone-url",d.url),el("p","","puis ces chiffres dans la page qui s'ouvre :"),el("strong","phone-digits",d.code.text.replace(/(\d{4})/,"$1 ")),count);
      clearInterval(left);const tick=()=>{const s=Math.max(0,Math.round(d.code.until-Date.now()/1000));count.textContent=s?"Valable encore "+Math.floor(s/60)+" min "+String(s%60).padStart(2,"0")+" s, une seule fois.":"Code expiré.";if(!s)clearInterval(left)};tick();left=setInterval(tick,1000);
    }catch(e){$("phone-text").textContent=e.message}
  };
  $("phone-open").onclick=async()=>{$("phone-dialog").showModal();const asks=()=>!$("phone-link").classList.contains("hidden"),load=async()=>{const [d,n]=await Promise.all([asks()?plus("telephone/suite",{}):plus("telephone"),api("/api/noyau").catch(()=>({devices:[]}))]);core=Object.fromEntries(n.devices.map(x=>[x.id,x]));view(d)};   // après ton accord chez Tailscale, Atlas continue seul
    known=null;try{await load()}catch(e){dialogError(e)}clearInterval(timer);timer=setInterval(()=>{if(!$("phone-dialog").open){clearInterval(timer);clearInterval(left);return}load().catch(()=>{})},4000)};
})();

// --- Partager une conversation
(()=>{
  let page=null,wait=null;
  const ask=save=>plus("partage",{chat:state.chat,hide:$("share-hide").checked,names:$("share-names").value,save});
  const load=()=>attempt("chat-share-text",async()=>{page=await ask(false);const view=await api("/api/artifacts",{kind:"html",content:page.html,title:"Partage"});$("share-view").src=view.url||"/artifact/"+view.id;$("chat-share-text").textContent=plural(page.messages,"message")+", "+plural(page.hidden,"passage caché","passages cachés")+". Relis avant d'envoyer."});
  $("share").onclick=()=>{$("chat-share-dialog").showModal();load()};$("share-hide").onchange=load;$("share-names").addEventListener("input",()=>{clearTimeout(wait);wait=setTimeout(load,500)});
  $("share-save").onclick=()=>attempt("chat-share-text",async()=>{const r=await ask(true);$("chat-share-text").textContent="Page enregistrée : "+r.path});
  $("share-download").onclick=()=>attempt("chat-share-text",async()=>{page=await ask(false);downloadBlob(page.name,new Blob([page.html],{type:"text/html"}))});
})();

// --- Connecteurs en ligne et packs
function loginButton(s){
  const b=button(s.login?.waiting?"Termine dans ton navigateur…":s.connected?"Se reconnecter":"Se connecter",async()=>{
    try{await plus("connecteur/login",{id:s.id});b.textContent="Termine dans ton navigateur…";for(let i=0;i<150&&$("connectors-dialog").open;i++){await new Promise(r=>setTimeout(r,2000));const d=await api("/api/connectors"),x=d.servers.find(y=>y.id===s.id);if(!x?.login?.waiting)break}await loadConnectors()}catch(e){dialogError(e)}
  },s.connected?"secondary":"primary");b.title="La page de connexion du service s'ouvre dans ton navigateur";return b;
}
(()=>{
  $("remote-form").addEventListener("submit",async e=>{
    e.preventDefault();const r=await attempt("cr-feedback",async()=>{if(!$("cr-url").value.trim())throw Error("Colle l'adresse du connecteur.");return await api("/api/connectors/add",{name:$("cr-name").value,url:$("cr-url").value,key:$("cr-key").value})},e.submitter);
    if(r){["cr-name","cr-url","cr-key"].forEach(i=>{$(i).value=""});$("cr-feedback").textContent="Ajouté. Appuie sur « Tester », ou sur « Se connecter » si le service le demande.";await loadConnectors().catch(()=>{})}
  });
  $("pack-file").onchange=async()=>{
    const f=$("pack-file").files[0];$("pack-file").value="";if(!f)return;
    await attempt("pack-result",async()=>{
      if(f.size>20*1024*1024)throw Error("Pack trop gros (20 Mo au plus).");
      const r=await plus("pack/load",{name:f.name,data:await base64File(f)}),count=x=>Array.isArray(x)?x.length:Number(x)||0;
      $("pack-result").textContent="Pack « "+r.name+" » ajouté : "+[plural(count(r.skills),"skill"),plural(count(r.agents),"agent"),plural(count(r.connectors),"connecteur")].join(", ")+". Tout est éteint : active ce que tu veux dans « Skills & agents » et ci-dessus."+(count(r.duplicates)?" Déjà présents : "+count(r.duplicates)+".":"")+(r.refused?.length?" "+r.refused.join(" "):"");
      await loadConnectors();
    });
  };
  const maker=$("pack-items").closest("details");
  maker.addEventListener("toggle",async()=>{
    if(!maker.open)return;
    try{
      const[a,b,c]=await Promise.all([api("/api/skills?filter=user&limit=200"),api("/api/skills?kind=agent&filter=user&limit=200"),api("/api/connectors")]);
      const rows=[...[...a.items,...b.items].map(x=>({id:"s:"+x.id,label:x.name})),...c.servers.map(x=>({id:"c:"+x.id,label:x.name+" (connecteur)"}))];
      choices("pack-items",rows,[]);if(!rows.length)$("pack-items").append(el("p","hint","Il faut au moins un skill ou un agent à toi, ou un connecteur."));
    }catch(e){dialogError(e)}
  });
  $("pack-build").onclick=()=>attempt("pack-result",async()=>{const all=chosen("pack-items"),r=await plus("pack/build",{name:$("pack-name").value,skills:all.filter(x=>x[0]==="s").map(x=>x.slice(2)),servers:all.filter(x=>x[0]==="c").map(x=>x.slice(2))});if(await downloadBlob(r.name,b64ToBlob(r.data)))$("pack-result").textContent="Pack « "+r.name+" » téléchargé, sans tes clés."});
})();

// --- v0.39.0 : créer des skills et des agents, par une phrase, à la main ou depuis un fichier
const TEMPLATES={
  skill:[
    {label:"Écrire un mail professionnel",name:"Mail professionnel",description:"Écrit un mail clair et poli. À utiliser quand je demande d'écrire ou de répondre à un mail.",body:"1. Repère à qui le mail s'adresse et ce que je veux obtenir.\n2. Propose un objet court.\n3. Écris 3 à 6 phrases simples, une idée par paragraphe.\n4. Termine par l'action attendue et une formule de politesse.\n5. S'il manque une information, laisse un blanc entre crochets, n'invente rien.",question:"Écris un mail pour décaler mon rendez-vous de mardi à jeudi"},
    {label:"Résumer un document",name:"Résumé de document",description:"Résume un document long en points clés. À utiliser quand je donne un texte ou un fichier à résumer.",body:"1. Dis en une phrase de quoi parle le document.\n2. Donne 5 points clés au plus, avec les chiffres et les dates exacts.\n3. Liste ce que je dois faire, et pour quand.\n4. Signale ce qui est flou ou contradictoire.\n5. N'ajoute rien qui ne soit pas dans le document.",question:"Résume ce texte : la réunion est avancée au 12 mars, il faut envoyer le budget avant le 5"},
    {label:"Suivre une liste de contrôle",name:"Liste de contrôle",description:"Vérifie un travail point par point. À utiliser quand je demande de contrôler quelque chose avant de l'envoyer.",body:"Contrôle chaque point et réponds par un tableau : point, OK ou à revoir, raison.\n\n- Point 1 : …\n- Point 2 : …\n- Point 3 : …\n\nTermine par la correction la plus urgente.",question:"Contrôle mon annonce avant que je la publie"}],
  agent:[
    {label:"Relecteur de documents",name:"Relecteur",description:"Relit mes textes et mes devis, et signale les erreurs. À utiliser pour contrôler un document.",body:"Tu es un relecteur attentif.\n1. Lis tout le document avant de répondre.\n2. Contrôle l'orthographe, les dates, les noms et chaque calcul.\n3. Présente les erreurs dans un tableau : passage, problème, correction.\n4. Ne change jamais le sens. Dis quand tu n'es pas sûr.",droits:["dossier","memoire"],question:"Contrôle ce devis : 3 portes à 120 €, total 380 €"},
    {label:"Organisateur de fichiers",name:"Organisateur",description:"Range et renomme les fichiers d'un dossier. À utiliser dans « Confier un travail » avec un dossier.",body:"Tu es un organisateur méthodique.\n1. Fais la liste des fichiers avant de toucher à quoi que ce soit.\n2. Range par année, puis par sujet.\n3. Garde le nom d'origine quand il est clair.\n4. Ne supprime rien : mets les doublons dans un dossier « À vérifier ».\n5. Termine par la liste de ce qui a bougé.",droits:["dossier","ecriture"],question:"Comment rangerais-tu un dossier de 200 photos ?"},
    {label:"Chercheur sur Internet",name:"Chercheur",description:"Cherche une information sur Internet et cite ses sources. À utiliser pour comparer ou vérifier un fait.",body:"Tu es un chercheur prudent.\n1. Reformule la question en une phrase.\n2. Consulte au moins trois pages différentes.\n3. Compare ce qu'elles disent et donne leur date.\n4. Réponds en 5 points au plus, avec l'adresse de chaque source.\n5. Dis clairement ce qui n'est pas confirmé.",droits:["web","memoire"],question:"Quelles questions poserais-tu avant d'acheter une pompe à chaleur ?"},
    {label:"Professeur patient",name:"Professeur patient",description:"Explique un sujet pas à pas, avec des exercices. À utiliser quand je veux apprendre ou comprendre.",body:"Tu es un professeur patient.\n1. Demande ce que je sais déjà si ce n'est pas clair.\n2. Explique avec des mots simples et un exemple de la vie courante.\n3. Une seule idée nouvelle à la fois.\n4. Pose une petite question pour vérifier, puis attends ma réponse.",droits:["memoire"],question:"Explique-moi ce qu'est une résistance électrique"}]
};
const creation=(()=>{
  const WORD={skill:"Skill",agent:"Agent"};
  let editing=null,groups=null,defaults=["dossier","web","memoire"];
  /** Une fiche proposée ou ajoutée, avec son texte à déplier. */
  function sheet(i){
    const box=el("div","creation-item"),d=el("details");box.append(el("strong","",WORD[i.kind]+" · "+i.name),el("p","",i.description));
    d.append(el("summary","","Lire la fiche"),el("pre","",i.body));box.append(d);
    if(i.kind==="agent")box.append(el("p","hint","Il peut lire et chercher. Il ne peut ni modifier tes fichiers, ni agir sur ton PC, tant que tu ne l'as pas permis."));
    return box;
  }
  async function refresh(){loadChatAgents();if($("skills-dialog").open)await loadSkills();else{const r=await api("/api/skills?limit=1");$("skills-count").textContent=r.counts.skill.enabled+r.counts.agent.enabled}}
  /** Carte commune à la discussion et à la fenêtre. `body` désigne la fiche : un message, ou les fiches elles-mêmes. */
  function build(c,body,done,more=[]){
    const box=el("div","creation-card"),note=el("p","hint"),bar=el("div","button-row"),added=c.added||[];note.setAttribute("role","status");
    const run=(b,work)=>async()=>{if(b)b.disabled=true;note.classList.remove("warning-text");try{await work();if(b)await refresh().catch(()=>{})}catch(e){note.textContent=e.message;note.classList.add("warning-text");if(b)b.disabled=false}};
    box.append(...c.items.map(sheet));
    if(!added.length){
      const go=iconButton("puzzle","Ajouter à Atlas",null,"primary");go.title="Range la fiche dans Atlas et l'active tout de suite";
      go.addEventListener("click",run(go,async()=>{const r=await plus("creer/ajouter",body);done(r.creation||{...c,added:r.added})}));
      bar.append(go);
      if(c.items.length===1){const e=button("Modifier avant",()=>open(c.items[0]),"secondary");e.title="Ouvre la fiche dans le formulaire";bar.append(e)}
      bar.append(...more);note.textContent="Rien n'est ajouté avant ton clic.";
    }else{
      note.textContent=added.map(a=>WORD[a.kind]+" « "+a.name+" »").join(" et ")+(added.length>1?" ajoutés et actifs.":" ajouté et actif.");note.classList.add("created");
      for(const a of added){
        if(a.kind==="agent"){const t=button("Lui confier un travail",()=>{closeAll();agentPanel.use(a.id)},"primary");t.title="Ouvre « Confier un travail » avec cet agent";const u=button("Discuter avec lui",run(null,()=>talk(a.id)),"secondary");u.title="Le choisit pour cette discussion";bar.append(t,u)}
        const e=button("Modifier"+(added.length>1?" "+a.name:""),()=>edit(a.id),"secondary");e.title="Texte, skills, IA et droits";bar.append(e);
      }
      const undo=button("Retirer",null,"secondary danger");undo.title="Met la fiche dans la corbeille d'Atlas";
      undo.addEventListener("click",run(undo,async()=>{const r=await plus("creer/retirer",body.message?body:{ids:added.map(a=>a.id)});done(r.creation||{...c,added:[]})}));bar.append(undo);
    }
    box.append(note,bar);return box;
  }
  const closeAll=()=>document.querySelectorAll("dialog[open]").forEach(d=>d.close());
  async function talk(id){
    await loadChatAgents();const sel=$("chat-agent");
    if(![...sel.options].some(o=>o.value===id))throw Error("Cet agent est éteint ou n'existe plus. Rallume-le dans « Skills & agents », puis réessaie.");
    sel.value=id;$("use-skills").checked=true;optionsNow();goToChat();
  }
  function card(msg){
    const again=button("Répondre avec des mots",()=>{const asked=state.messages[state.messages.indexOf(msg)-1];if(asked?.role==="user"&&!state.busy)resendFrom(asked,stripAttach(asked.content),{create:false})},"secondary");
    again.title="Pose la même question à ton IA, sans créer de fiche";
    const box=build(msg.metadata.creation,{chat:state.chat,message:msg.id},c=>{msg.metadata.creation=c;box.replaceWith(card(msg))},[again]);return box;
  }
  function place(target,c){const box=$(target);box.replaceChildren(build(c,{items:c.items},n=>place(target,n)))}
  async function fromChat(b){
    b.disabled=true;b.textContent="Atlas écrit la méthode…";
    try{
      const r=await plus("creer/discussion",{chat:state.chat}),full=await api("/api/skills/item?id="+encodeURIComponent(r.added[0].id)),c={items:[full],added:r.added};
      const show=(old,n)=>{const box=build(n,{items:n.items},x=>show(box,x));old.replaceWith(box)};show(b,c);await refresh().catch(()=>{});
    }catch(e){popError(e);b.disabled=false;b.textContent="En faire un skill"}
  }
  // Formulaire
  async function extras(it){
    if(!groups){const d=await plus("agent");groups=d.groups}
    choices("skill-rights",Object.entries(groups).map(([id,label])=>({id,label})),it?.droits===null?Object.keys(groups):it?.droits||defaults);
    const rows=(await api("/api/skills?filter=enabled&limit=200")).items,mine=it?.skills||[];
    choices("skill-links",rows.map(s=>({id:s.id,label:s.name})),rows.filter(s=>mine.includes(s.id)||mine.includes(s.name)).map(s=>s.id));
    $("skill-links").querySelectorAll("label").forEach((l,i)=>{l.title=rows[i].description});
    const names=[...$("model").options].filter(o=>o.value&&o.value!=="auto"&&!isOnline(o.value)).map(o=>o.value),ia=it?.ia||"";
    $("skill-model").replaceChildren(new Option("Automatique",""),...names.map(n=>new Option(n,n)),...(ia&&!names.includes(ia)?[new Option(ia+" (absente)",ia)]:[]));$("skill-model").value=ia;
  }
  function kind(){
    const agent=$("skill-kind").value==="agent";$("agent-extra").classList.toggle("hidden",!agent);
    $("skill-template").replaceChildren(new Option("Page blanche",""),...TEMPLATES[$("skill-kind").value].map((t,i)=>new Option(t.label,i)));
  }
  async function fill(it,saved){
    editing=saved?it:null;$("skill-form-heading").textContent=saved?"Modifier « "+it.name+" »":"Écrire un skill ou un agent";
    $("skill-kind").value=it?.kind||$("skill-kind").value;kind();$("skill-kind").disabled=$("skill-name").disabled=$("skill-template").disabled=!!saved;
    $("skill-name").value=it?.name||"";$("skill-description").value=it?.description||"";$("skill-body").value=it?.body||"";
    $("skill-question").value=it?.question||it?.tests?.[0]?.question||"";$("skill-try-state").textContent="";$("skill-try-answer").classList.add("hidden");
    let tests=it?.tests||[];if(saved)try{tests=await api("/api/skills/tests?kind="+it.kind+"&name="+encodeURIComponent(it.name))}catch{}
    $("skill-tests").value=tests.map(x=>x.question+" => "+x.expect.join(", ")).join("\n");
    $("skill-save").textContent=saved?"Enregistrer":"Ajouter à Atlas";$("skill-cancel").classList.toggle("hidden",!it);
    await extras(it);
  }
  async function open(it,saved=false){
    if(!$("skills-dialog").open){closeAll();$("skills-open").click()}
    await fill(it,saved);$("skill-form").scrollIntoView({behavior:"smooth"});$("skill-body").focus({preventScroll:true});
  }
  const edit=async id=>{try{await open(await api("/api/skills/item?id="+encodeURIComponent(id)),true)}catch(e){dialogError(e)}};
  const values=()=>({kind:$("skill-kind").value,name:$("skill-name").value,description:$("skill-description").value,body:$("skill-body").value,category:editing?.category||"",tools:editing?.tools||"",
    ...($("skill-kind").value==="agent"?{skills:chosen("skill-links"),ia:$("skill-model").value,droits:chosen("skill-rights")}:{})});
  $("skill-kind").addEventListener("change",()=>{kind()});
  $("skill-template").addEventListener("change",()=>{
    const t=TEMPLATES[$("skill-kind").value][$("skill-template").value],i=$("skill-template").value;
    fill(t?{...t,kind:$("skill-kind").value}:null).then(()=>{$("skill-template").value=i}).catch(dialogError);
  });
  $("skill-save").addEventListener("click",async()=>{
    try{
      const e=editing,v=values(),saved=await api("/api/skills/save",{...v,overwrite:!!e});
      if($("skill-tests").value.trim()||e)await api("/api/skills/tests/save",{kind:saved.kind,name:saved.name,tests:$("skill-tests").value});
      await fill(null);sk.kind=saved.kind;sk.offset=0;$("skills-filter").value="user";$("skills-avis").value="";$("skills-query").value="";setSkillTab();await loadSkills();$("skills-list").closest(".panel").scrollIntoView({behavior:"smooth"});
      $("skill-try-state").textContent="« "+saved.name+" » est "+(e?"enregistré.":"ajouté et actif.");
    }catch(err){dialogError(err)}
  });
  $("skill-cancel").addEventListener("click",()=>fill(null).catch(dialogError));
  $("skill-try").addEventListener("click",async()=>{
    $("skill-try-answer").classList.add("hidden");
    const r=await attempt("skill-try-state",()=>{$("skill-try-state").textContent="Ton IA répond…";return plus("creer/essayer",{...values(),question:$("skill-question").value})},$("skill-try"));
    if(!r)return;
    renderText($("skill-try-answer"),r.answer);$("skill-try-answer").classList.remove("hidden");
    $("skill-try-state").textContent="Réponse de "+r.model+" en "+String(r.seconds).replace(".",",")+" s. "+(r.picked?"Atlas choisirait bien cette fiche pour cette demande.":"Atlas ne choisirait pas cette fiche tout seul : reprends les mots de ta demande dans « Ce qu'il fait ».");
  });
  $("evo-create").addEventListener("click",async()=>{
    const r=await attempt("create-feedback",()=>{$("create-result").replaceChildren();$("create-feedback").textContent="Ton IA écrit la fiche…";return plus("creer",{kind:$("create-kind").value,request:$("evo-request").value})},$("evo-create"));
    if(r){$("create-feedback").textContent="";place("create-result",r)}
  });
  // Fichiers, choisis ou glissés n'importe où dans la fenêtre
  async function read(files){
    const out=$("create-file-result"),lines=[];let filter="";
    for(const f of [...files].slice(0,10)){
      out.textContent="Lecture de "+f.name+"…";
      try{
        if(f.size>20*1024*1024)throw Error("trop gros (20 Mo au plus).");
        const r=await plus("creer/fichier",{name:f.name,data:await base64File(f),kind:sk.kind});
        if(r.item){lines.push(WORD[r.item.kind]+" « "+r.item.name+" » ajouté, éteint."+(r.incomplete?" Sa description est à compléter avec « Modifier ».":""));sk.kind=r.item.kind;filter="user";$("skills-query").value=""}
        else{const p=r.pack;lines.push("« "+f.name+" » : "+plural(p.skills,"skill")+" et "+plural(p.agents,"agent")+", éteints."+(p.connectors?.length?" Connecteurs ajoutés, éteints : "+p.connectors.join(", ")+".":"")+(p.duplicates?" Déjà présents : "+p.duplicates+".":""));if(p.agents&&!p.skills)sk.kind="agent";else if(p.skills)sk.kind="skill";filter="lib";$("skills-query").value="pack/"+p.name}
      }catch(e){lines.push(f.name+" : "+e.message)}
    }
    out.textContent=lines.join(" ")+(filter?" Lis la fiche, puis coche-la dans la liste ci-dessous.":"");
    if(filter){$("skills-filter").value=filter;$("skills-avis").value="";sk.offset=0;setSkillTab();await loadSkills().catch(dialogError)}
  }
  $("create-file").addEventListener("change",async()=>{const f=[...$("create-file").files];$("create-file").value="";if(f.length)await read(f)});
  const zone=$("skills-dialog"),dragged=e=>[...(e.dataTransfer?.types||[])].includes("Files");
  zone.addEventListener("dragover",e=>{if(!dragged(e))return;e.preventDefault();e.stopPropagation();e.dataTransfer.dropEffect="copy";zone.classList.add("dropping")});
  zone.addEventListener("dragleave",e=>{if(!zone.contains(e.relatedTarget))zone.classList.remove("dropping")});
  zone.addEventListener("drop",e=>{if(!dragged(e))return;e.preventDefault();e.stopPropagation();zone.classList.remove("dropping");read(e.dataTransfer.files)});
  $("skills-open").addEventListener("click",()=>{if(!editing&&!$("skill-body").value)fill(null).catch(()=>{})});
  kind();
  return {card,fromChat,edit};
})();
const editSkill=id=>creation.edit(id);
