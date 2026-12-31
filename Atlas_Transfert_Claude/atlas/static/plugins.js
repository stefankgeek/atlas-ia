"use strict";
// Plugins (v0.79.0) : installés en haut, tout le catalogue dessous, ajout à la main, et ce que le chat en montre. Utilise $, el, button, api (app.js) et plus, attempt (agent.js).
const plugins=(()=>{
  const STATE={travail:["Travaille","loaded"],veille:["En veille","tested"],bloque:["Bloqué","warn"],eteint:["Éteint","off"],installation:["Installation…","loaded"]};
  const CHECK={complet:["Vérifié","Atlas l'a installé et l'a fait travailler, sur Windows et Linux","tested"],"":["Non vérifié","Personne ne l'a essayé pour Atlas. N'ajoute que ce en quoi tu as confiance","off"]};
  const POLICY={ask:"Demander",auto:"Toujours autoriser",off:"Désactivé"};
  let view=null,query={q:"",domaine:"",origine:"",debut:0},shown=[],opened="",timer=null,wait=null,turn=0;
  const pill=(text,cls="",tip="")=>{const p=el("span","pill"+(cls?" "+cls:""),text);if(tip)p.title=tip;return p};
  const details=(title,...rows)=>{const d=el("details","plugin-more");d.append(el("summary","",title),...rows);return d};
  const act=async(path,body)=>{view=await plus("plugins/"+path,body);render();if(path==="retirer")search();return view};
  const run=(path,body,btn)=>attempt("plugins-note",()=>act(path,body),btn);
  const say=text=>{$("plugins-note").classList.remove("warning-text");$("plugins-note").textContent=text};

  function text(p,box){
    /* Texte d'une fiche : français, ou traduction automatique avec l'original à un clic. */
    const line=el("p","plugin-text",p.fr||p.text);box.append(line);
    if(!p.english||!p.text)return;
    const small=el("p","meta plugin-lang");box.append(small);
    const set=()=>{small.replaceChildren();if(p.fr){let original=false;const b=button("Voir l'original",()=>{original=!original;line.textContent=original?p.text:p.fr;b.textContent=original?"Voir la traduction":"Voir l'original"},"quiet");small.append("Traduction automatique, faite sur ce PC. ",b)}
      else{const b=button("Traduire en français",async()=>{b.disabled=true;b.textContent="Traduction…";try{const r=await plus("plugins/traduire",{id:p.id});p.fr=r.fr;line.textContent=r.fr;set()}catch(e){small.replaceChildren(el("span","warning-text",e.message))}},"quiet");b.title="L'IA de ce PC traduit la fiche. Les commandes et les noms d'outils ne changent pas";small.append("Texte d'origine. ",b)}};
    set();
  }
  function keyForm(rows,send,label){
    const form=el("form","plugin-keys");
    for(const k of rows){const l=el("label","field",k.label+(k.given?" (déjà donnée)":""));const i=el("input");i.type=k.secret?"password":"text";i.autocomplete="off";i.maxLength=4000;i.dataset.key=k.name;i.placeholder=k.given?"Laisse vide pour la garder":k.secret?"Gardée dans le coffre de ce PC":"";l.append(i);form.append(l)}
    const b=el("button","primary",label);form.append(b);
    form.addEventListener("submit",e=>{e.preventDefault();send(Object.fromEntries([...form.querySelectorAll("input")].filter(i=>i.value.trim()).map(i=>[i.dataset.key,i.value.trim()])),b)});
    return form;
  }
  const values=form=>form?Object.fromEntries([...form.querySelectorAll("input")].filter(i=>i.value.trim()).map(i=>[i.dataset.key,i.value.trim()])):{};

  // ---------- plugins installés
  function mine(p){
    const card=el("article","connector-card plugin-card"),head=el("div","connector-head"),name=el("div"),[label,cls]=STATE[p.state]||STATE.eteint,[checked,tip,look]=CHECK[p.check]||CHECK[""];
    name.append(el("strong","",p.title),el("small","",p.origin+" · version "+p.version+(p.uses?" · "+plural(p.uses,"utilisation"):"")));
    const tog=el("label","memory-toggle"),cb=el("input");cb.type="checkbox";cb.checked=p.on;cb.disabled=view.job.active;cb.setAttribute("aria-label","Allumer "+p.title);tog.append(cb,document.createTextNode(" Allumé"));
    tog.title=p.ready?"Atlas ne s'en sert que s'il est allumé et utile à ta demande":"Le premier allumage installe son programme";
    cb.addEventListener("change",async()=>{if(!await run("allumer",{id:p.id,on:cb.checked}))cb.checked=!cb.checked});
    head.append(name,pill(label,cls),pill(checked,look,tip),...(p.loose?[pill("Version non fixée","warn","Une nouvelle version pourrait s'installer sans te prévenir")]:[]),tog);
    card.append(head);text(p,card);
    if(p.error)card.append(el("p","hint warning-text",p.error));
    if(p.setup)card.append(el("p","hint","À faire de ton côté : "+p.setup));
    const waiting=p.keys.filter(k=>!k.given);
    if(waiting.length)card.append(keyForm(waiting,(keys,b)=>run("cles",{id:p.id,keys},b),"Garder la clé"));
    if(p.pending){const box=el("div","approval-card");box.append(el("strong","","La version "+p.pending.version+" demande plus de droits"));for(const m of p.pending.more)box.append(el("p","","• "+m));const row=el("div","approval-actions");row.append(button("Garder l'ancienne",()=>run("accepter",{id:p.id,yes:false}),"secondary"),button("Accepter la nouvelle",()=>run("accepter",{id:p.id,yes:true}),"primary"));box.append(row);card.append(box)}
    const more=el("div");
    more.append(el("h4","","Ce qu'il peut faire"));for(const r of p.rights)more.append(el("p","hint","• "+r));for(const r of p.refused)more.append(el("p","hint","• Non pris en charge. "+r));
    if(p.tools.length){more.append(el("h4","","Ses outils ("+p.tools.length+")"));for(const t of p.tools){const row=el("div","connector-tool"),tx=el("div"),sel=el("select");tx.append(el("strong","",t.name),el("small","",t.text));for(const[k,v]of Object.entries(POLICY))sel.append(new Option(v,k));sel.value=t.policy;sel.setAttribute("aria-label","Règle de "+t.name);sel.addEventListener("change",()=>run("regle",{server:t.server,tool:t.name,policy:sel.value}));row.append(tx,sel);more.append(row)}}
    if(p.recent.length){more.append(el("h4","","Activité"));for(const r of p.recent)more.append(el("p","hint",when(r.at)+" · "+r.tool+(r.ok?"":" · échec")))}
    if(p.lessons.length){more.append(el("h4","","Savoir-faire appris"));for(const l of p.lessons)more.append(el("p","hint","• "+l.words.join(", ")+" · "+plural(l.count,"réussite")+(l.stale?" · à revérifier":"")));more.append(el("p","hint","Ces fiches se lisent, se corrigent et s'effacent dans « Mémoire »."))}
    more.append(el("p","hint","Licence : "+p.license));
    if(p.url){const a=el("a","","Voir sa page");a.href=p.url;a.target="_blank";a.rel="noopener noreferrer";more.append(a)}
    const d=details("Droits, outils, activité",more);d.open=opened===p.id;d.addEventListener("toggle",()=>{if(d.open)opened=p.id;else if(opened===p.id)opened=""});card.append(d);
    const bar=el("div","button-row");
    if(p.newer)bar.append(button("Mettre à jour ("+p.newer.label+")",e=>run("mettre-a-jour",{id:p.id},e.target),"primary"));
    if(p.previous)bar.append(button("Revenir à "+p.previous,()=>confirm("Remettre la version précédente de « "+p.title+" » ?")&&run("revenir",{id:p.id}),"secondary"));
    if(p.loose)bar.append(button("Fixer la version",e=>attempt("plugins-note",async()=>{const r=await plus("plugins/fixer",{id:p.id});view=r.view;render();say("Version fixée : "+r.pinned.version)},e.target),"secondary"));
    for(const s of p.remote){const b=button("Se connecter",()=>attempt("plugins-note",async()=>{await plus("connecteur/login",{id:s});say("Termine dans ton navigateur, puis reviens ici.")}),"secondary");b.title="La page de connexion du service s'ouvre dans ton navigateur";bar.append(b)}
    more.append(button("Retirer",()=>confirm("Retirer « "+p.title+" » ? Tes fichiers et tes notes restent.")&&run("retirer",{id:p.id}),"secondary danger"));
    if(bar.childElementCount)card.append(bar);return card;
  }

  // ---------- catalogue
  function found(p){
    const card=el("article","connector-card plugin-card"),head=el("div","connector-head"),name=el("div"),[checked,tip,look]=CHECK[p.check]||CHECK[""];
    name.append(el("strong","",p.title),el("small","",p.origins.join(", ")+" · version "+p.version));
    const go=p.installed?button("Installé : le voir",()=>show(p.id),"quiet"):p.blocked?pill("Pas installable","off",p.blocked):button("Voir et installer",()=>open(p.id),"secondary");
    head.append(name,pill(checked,look,tip),...(p.account===true?[pill("Compte nécessaire","off","Il faut une clé ou un compte chez ce service")]:p.account===false?[]:[pill("Compte : inconnu","off","Sa fiche ne le dit pas")]),go);
    card.append(head);text(p,card);if(p.blocked)card.append(el("p","hint",p.blocked));return card;
  }
  async function open(id,chat){
    /* Fiche complète, avec les droits, avant tout téléchargement. */
    const p=await plus("plugins/fiche?id="+encodeURIComponent(id)).catch(e=>{popError(e);return null});if(!p)return;
    const dialog=$("plugin-sheet"),body=$("plugin-sheet-body");$("plugin-sheet-title").textContent=p.title;body.replaceChildren();
    const [checked,tip,look]=CHECK[p.check]||CHECK[""],pills=el("div","button-row");pills.append(pill(checked,look,tip),pill(p.account===true?"Compte nécessaire":p.account===false?"Sans compte":"Compte : inconnu","off"));body.append(pills);text(p,body);
    if(!p.check)body.append(el("p","hint warning-text","Atlas n'a pas essayé ce plugin. Installe-le seulement si tu fais confiance à son auteur."));
    body.append(el("h3","","Ce qu'il pourra faire"));for(const r of p.rights)body.append(el("p","hint","• "+r));for(const r of p.refused)body.append(el("p","hint","• Non pris en charge. "+r));
    if(p.setup)body.append(el("p","hint","À faire de ton côté : "+p.setup));
    if(p.needs.length)body.append(el("p","hint","Atlas téléchargera aussi "+p.needs.join(" et ")+", depuis le site officiel, dans son propre dossier. Rien d'autre ne change sur ton PC."));
    body.append(el("p","hint","Source : "+p.origins.join(", ")+" · version "+p.version+" · licence "+p.license));
    if(p.url){const a=el("a","","Voir sa page");a.href=p.url;a.target="_blank";a.rel="noopener noreferrer";body.append(a)}
    const note=el("p","hint");note.id="plugin-sheet-note";note.setAttribute("role","status");const bar=el("div","button-row");
    let form=null;if(p.keys.length&&!p.installed){form=keyForm(p.keys,()=>{},"");form.querySelector("button").remove();body.append(el("h3","","Sa clé"),form)}
    const start=on=>async e=>{const r=await attempt("plugin-sheet-note",()=>plus("plugins/installer",{id:p.id,on,keys:values(form)}),e.target);if(r){view=r;dialog.close();await show(p.id)}};
    if(p.blocked)body.append(el("p","hint warning-text",p.blocked));
    else if(p.installed)bar.append(button("L'allumer",async e=>{const r=await attempt("plugin-sheet-note",()=>plus("plugins/allumer",{id:p.id,on:true}),e.target);if(r){view=r;dialog.close();await show(p.id)}},"primary"));
    else{const a=button("Installer et allumer",start(true),"primary"),b=button("Installer seulement",start(false),"secondary");b.title="Il reste éteint : tu l'allumes quand tu veux";bar.append(a,b)}
    bar.append(button(chat?"Continuer sans":"Fermer",()=>dialog.close(),"secondary"));body.append(bar,note);if(!dialog.open)dialog.showModal();
  }
  const filtered=()=>!!(query.q.trim()||query.domaine||query.origine);
  async function search(more=false){
    const mine=++turn;query.debut=more?shown.length:0;
    const r=await attempt("plugins-note",()=>plus("plugins/chercher?"+new URLSearchParams(query)));if(!r||mine!==turn)return;
    shown=more?[...shown,...r.items]:r.items;
    const list=$("plugins-found");if(!more)list.replaceChildren();list.append(...r.items.filter(p=>filtered()||!p.installed).map(found));sections();
    if(!r.total)list.append(el("p","hint",query.q?"Aucun plugin ne correspond. Essaie d'autres mots, ou ajoute le tien.":"Aucun plugin dans ce domaine pour l'instant."));
    $("plugins-total").textContent=plural(r.total-(filtered()?0:view.mine.filter(p=>p.listed).length),"plugin");$("plugins-next").classList.toggle("hidden",shown.length>=r.total);
  }

  // ---------- affichage
  function job(){
    const j=view.job;$("plugins-job").classList.toggle("hidden",!j.active&&!j.error&&!j.done);$("plugins-step").textContent=j.active?j.step:j.error||j.done;$("plugins-step").classList.toggle("warning-text",!!j.error);
    const bar=$("plugins-bar");bar.classList.toggle("hidden",!j.active);if(j.share==null)bar.removeAttribute("value");else bar.value=j.share;$("plugins-stop").classList.toggle("hidden",!j.active);
  }
  function domains(){
    const sel=$("plugins-domain"),keep=sel.value;sel.replaceChildren(new Option("Tous les domaines",""),...view.domains.map(d=>new Option(d.name+" ("+d.count+")"+(d.mine?" ★":""),d.id)));sel.value=keep;
    if(!$("plugins-mine-domains").contains(document.activeElement))choices("plugins-mine-domains",view.domains.map(d=>({id:d.id,label:d.name+(d.count?"":" (vide)")})),view.domains.filter(d=>d.mine).map(d=>d.id));
  }
  function sections(){
    /* Une recherche montre tout au même endroit ; sinon, les plugins installés sont en haut. */
    $("plugins-mine").classList.toggle("hidden",filtered()||!view?.mine.length);$("plugins-title").textContent=filtered()?"Résultats":"À installer";
  }
  function clear(){query={q:"",domaine:"",origine:"",debut:0};for(const i of ["plugins-query","plugins-domain","plugins-origin"])$(i).value=""}
  function render(){
    if(!view)return;$("plugins-count").textContent=view.mine.length;
    sections();job();
    const list=$("plugins-list");if(!list.contains(document.activeElement)||!["INPUT","SELECT"].includes(document.activeElement.tagName)||document.activeElement.type==="checkbox")list.replaceChildren(...view.mine.map(mine));
    domains();$("plugins-date").textContent="Catalogue du "+(view.date||"").slice(0,10).split("-").reverse().join("/")+(view.fault?" · "+view.fault:"");
    const src=$("plugins-sources");src.replaceChildren(...view.sources.map(s=>noteItem(s.repo,plural(s.count,"plugin")+(s.error?" · "+s.error:""),button("Retirer",()=>run("source/retirer",{repo:s.repo}),"secondary"))));
    clearInterval(timer);if(view.job.active)timer=setInterval(async()=>{try{view=await plus("plugins");render();if(!view.job.active){await loadConnectors().catch(()=>{});search()}}catch(e){}},900);
  }
  async function show(id=""){
    if(id){opened=id;clear()}if(!$("plugins-dialog").open)$("plugins-dialog").showModal();
    try{view=await plus("plugins/ouvrir",{});render();await search();if(id)$("plugins-mine").scrollIntoView({block:"start"})}catch(e){say(e.message)}
  }
  async function add(body,btn){
    const r=await attempt("plugins-note",()=>plus("plugins/ajouter",body),btn);if(!r)return;
    view=r.view;for(const i of ["plugins-url","plugins-folder"])$(i).value="";$("plugins-add").open=false;opened=r.id||"";clear();render();await search();
    if(r.source)say("Catalogue « "+r.source+" » ajouté : "+plural(r.count,"plugin")+".");else say("« "+r.title+" » est ajouté et indexé. Il est éteint et non vérifié : lis ce qu'il peut faire, puis allume-le.");
  }

  // ---------- dans le chat
  const judge=async(msg,id,what)=>{const r=await plus("plugins/avis",{chat:state.chat,message:msg.id,id,what});msg.metadata=r.metadata;return r};
  function used(msg){
    /* « Plugin utilisé : X », sa version, et ce que la personne en pense. */
    const meta=msg.metadata,all=new Map();
    for(const t of meta.tools||[])if(t.plugin){const p=all.get(t.plugin.id)||{...t.plugin,steps:[]};p.steps.push(t);all.set(t.plugin.id,p)}
    for(const p of meta.plugins||[])if(!all.has(p.id))all.set(p.id,{...p,steps:[]});
    if(!all.size)return null;
    const box=el("div","plugin-used");
    for(const p of all.values()){
      const line=el("div","plugin-line"),good=p.steps.filter(t=>!t.error).length,ran=p.steps.filter(t=>!t.refused),t=el("div");
      t.append(el("strong","",(ran.length||p.skills?"Plugin utilisé : ":"Plugin proposé, non utilisé : ")+p.name),el("small","","version "+p.version+(p.steps.length?" · "+plural(ran.length,"action")+(ran.length?", "+plural(good,"réussie"):""):"")+(p.skills?" · méthode : "+p.skills.join(", "):"")));line.append(t);
      if(msg.id&&state.chat>0){
        const row=el("span","button-row"),said=(meta.plugin_votes||{})[p.id];
        for(const [what,label,tip,ok] of [["reussi","Ça a marché","Atlas garde la méthode dans son savoir-faire",good>0],["bon","Bon choix","Pour une demande proche, Atlas le prendra en premier",true],["mauvais","Mauvais choix","Pour une demande proche, Atlas ne le prendra plus",true]]){
          if(!ok)continue;const b=button(label,async()=>{for(const x of row.children)x.disabled=true;try{const r=await judge(msg,p.id,what);box.replaceWith(used(msg));if(r.notes?.length)showNotice("Savoir-faire gardé : « "+r.notes[0].title+" ». Tu le retrouves dans « Mémoire ».")}catch(e){dialogError(e);for(const x of row.children)x.disabled=false}},"quiet");b.title=tip;b.setAttribute("aria-pressed",String(said===what));row.append(b)}
        line.append(row)}
      box.append(line);
    }
    for(const n of meta.plugin_notes||[])box.append(el("p","meta","Savoir-faire gardé : « "+n.title+" »"));
    return box;
  }
  function offer(msg){
    /* Un plugin conviendrait, mais il est absent ou éteint : la personne choisit. */
    const o=msg.metadata.plugin_offer;if(!o||o.refused)return null;
    const card=el("div","approval-card plugin-offer");card.append(el("strong","","Le plugin « "+o.title+" » pourrait faire ça"),el("p","",o.text));
    card.append(el("p","meta",(o.installed?"Il est installé, mais éteint.":"Il n'est pas installé.")+(o.check?" Vérifié par Atlas.":" Non vérifié par Atlas.")+(o.account?" Un compte est nécessaire.":"")+(o.english?" Sa fiche est en anglais.":"")));
    const row=el("div","approval-actions");row.append(button("Continuer sans",async()=>{try{await judge(msg,o.id,"sans")}catch(e){}card.remove()},"secondary"),button(o.installed?"Voir et allumer":"Voir et installer",()=>open(o.id,true),"primary"));card.append(row);return card;
  }

  $("plugins-open").addEventListener("click",()=>show());
  $("plugins-query").addEventListener("input",()=>{clearTimeout(wait);wait=setTimeout(()=>{query.q=$("plugins-query").value;search()},300)});
  $("plugins-domain").onchange=()=>{query.domaine=$("plugins-domain").value;search()};$("plugins-origin").onchange=()=>{query.origine=$("plugins-origin").value;search()};
  $("plugins-next").onclick=()=>search(true);$("plugins-stop").onclick=()=>run("arreter",{});
  $("plugins-save-domains").onclick=async()=>{if(await run("domaines",{domains:chosen("plugins-mine-domains")})){say("C'est noté : ces domaines passent devant.");search()}};
  $("plugins-refresh").onclick=async e=>{say("Lecture du catalogue sur GitHub…");if(await run("actualiser",{},e.target)){say(view.fault||"Catalogue à jour.");search()}};
  $("plugins-updates").onclick=async e=>{say("Recherche des nouvelles versions…");const r=await run("versions",{},e.target);if(r)say(r.found?plural(r.found,"mise à jour disponible","mises à jour disponibles")+". Rien n'est installé sans ton clic.":view.fault||"Tout est à jour.")};
  $("plugins-file").onchange=async()=>{const f=$("plugins-file").files[0];$("plugins-file").value="";if(!f)return;if(f.size>100*1024*1024)return say("Plugin trop gros (100 Mo au plus).");say("Lecture du plugin…");await add({name:f.name,data:await base64File(f)})};
  $("plugins-pick").onclick=()=>attempt("plugins-note",async()=>{const r=await plus("outils/dossier",{});if(r.path)$("plugins-folder").value=r.path});
  $("plugins-add-folder").onclick=e=>add({folder:$("plugins-folder").value},e.target);
  $("plugins-add-url").onclick=e=>{say("Lecture du dépôt sur GitHub…");add({url:$("plugins-url").value},e.target)};
  plus("plugins").then(r=>{view=r;$("plugins-count").textContent=r.mine.length}).catch(()=>{});
  return {show,open,used,offer};
})();
