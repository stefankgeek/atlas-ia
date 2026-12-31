"use strict";
// Mini-datacenter (v0.48.0). Utilise les outils de app.js et agent.js ($, el, button, api, noteItem, when, plural).
(()=>{
  const KIND={telephone:"Téléphone",tablette:"Tablette",mini:"Mini-ordinateur",nas:"NAS",portable:"PC portable",pc:"PC",serveur:"Serveur"},COLORS=["#176c60","#8a5a1f","#3d5fa8","#8d3f6d","#5b6b2a","#6a4bb0"];
  const MODE={auto:"Le plus rapide pour une réponse habituelle. Un appareil qui ralentit l'ensemble n'est jamais retenu.",performance:"Le plus rapide, sans mettre aucun appareil au repos. Les notes de fond restent sur ce PC tant qu'il est libre.",intensif:"Chaque appareil reçoit un nouveau travail dès qu'il a fini : réseaux plus grands, adaptés à sa taille, et carte graphique des autres PC. Ils relisent aussi tes fiches et préparent l'index, si tu les partages avec eux. Monte les curseurs de puissance plus bas : le plus petit des deux réglages compte. Plus d'électricité et de chaleur.",
    capacite:"Utilise d'abord la mémoire des appareils, pour garder celle de ce PC libre ou charger une plus grosse IA.",
    eco:"Le moins d'énergie par réponse. Les appareils dorment quand ils n'ont rien à faire.",apprentissage:"Comme Automatique, avec une petite expérience tous les quarts d'heure."};
  const num=(n,digits=0)=>n==null?"–":Number(n).toLocaleString("fr-FR",{maximumFractionDigits:digits}),gib=n=>num(n,1)+" Gio",short=n=>n.replace(/^llama\.cpp\/(sur-ce-pc\/)?/,"");
  let data=null,timer=null,left=null,invited="",seen={};
  const call=(path,body)=>api("/api/parc"+(path?"/"+path:""),body);
  const say=t=>{$("parc-text").textContent=t||""};
  const act=(path,body,done)=>async()=>{say("");try{draw(await call(path,body));if(done)say(done)}catch(e){say(e.message)}};
  function fact(name,value,part){const d=el("div");d.append(el("span","",name),el("b","",value));if(part!=null){const g=el("div","parc-gauge"),i=el("i");i.style.width=Math.max(0,Math.min(100,part))+"%";g.append(i);d.append(g)}return d}
  function options(id,rows,value){const s=$(id),key=JSON.stringify(rows);if(seen[id]!==key){const old=s.value;seen[id]=key;s.replaceChildren(...rows.map(([v,t])=>new Option(t,v)));if(rows.some(r=>r[0]===old))s.value=old}if(value!==undefined&&document.activeElement!==s)s.value=value}
  /** Ne redessine une partie que si elle a changé, et jamais pendant qu'on y écrit. */
  function part(id,key,nodes){const box=$(id),k=JSON.stringify(key);if(seen[id]===k||box.contains(document.activeElement)&&document.activeElement.matches("input,select,textarea"))return;const open=[...box.querySelectorAll("details[open]")].map(d=>d.dataset.key);seen[id]=k;box.replaceChildren(...nodes());box.querySelectorAll("details").forEach(d=>{if(open.includes(d.dataset.key))d.open=true})}
  function copyRow(text){const r=el("div","parc-copy"),c=el("code","",text);r.append(c,button("Copier",async e=>{await navigator.clipboard.writeText(text);say("Copié.")},"secondary"));return r}
  function qr(rows){
    const n=rows.length,svg=svgEl("svg",{viewBox:`-4 -4 ${n+8} ${n+8}`,class:"phone-qr",role:"img","aria-label":"Code à photographier avec l'appareil","shape-rendering":"crispEdges"});let path="";
    rows.forEach((r,y)=>[...r].forEach((v,x)=>{if(Number(v))path+=`M${x} ${y}h1v1h-1z`}));svg.append(svgEl("rect",{x:-4,y:-4,width:n+8,height:n+8,fill:"#fff"}),svgEl("path",{d:path,fill:"#000"}));return svg;
  }
  function toPhone(){$("parc-dialog").close();$("phone-open").click()}
  /** Un téléphone relié qui ne prête rien : ce qui manque, et le bouton pour le lui demander. */
  function phone(p){
    const c=el("section","parc-device"),head=el("div","parc-device-head"),row=el("div","button-row");
    head.append(el("strong","",p.name),el("small","","Téléphone"),el("span","pill off",p.asked?"attend ta réponse":p.open?"télécommande seulement":"page fermée"));
    c.append(head,el("p","hint",p.asked?"Demande faite. "+(p.open?"Sur le téléphone":"Ouvre "+p.url+" sur le téléphone, Tailscale allumé, puis")+(p.open?", touche « Prêter sa puissance ».":" touche « Prêter sa puissance »."):
      p.open?"Il est relié à Atlas, mais son partage a été arrêté sur le téléphone.":"Il aidera ce PC dès que sa page d'Atlas sera ouverte. Dernière visite : "+when(p.seen)+"."));
    if(!p.asked){row.append(button("Utiliser sa puissance",act("demander",{id:p.id}),"primary"));c.append(row)}
    return c;
  }
  async function invite(){
    say("");try{
      if(!data.on)draw(await call("marche",{on:true}));
      const d=await call("inviter",{}),box=$("parc-invite"),text=el("div"),count=el("p","hint"),more=el("details"),inside=el("div");invited="";
      inside.append(qr(d.qr),el("p","hint","Installe Termux depuis F-Droid. Ce dessin contient la ligne à y coller, pas une adresse : l'appareil photo seul ouvrirait une recherche."));more.append(el("summary","","Android avec Termux, pour travailler écran éteint"),inside);
      text.append(el("h4","","Un téléphone ou une tablette"),el("p","hint","Rien à installer dessus, sauf Tailscale. Atlas affiche un dessin à photographier."),button("Relier un téléphone",toPhone,"primary"),
        el("h4","","Raspberry Pi, NAS, Linux ou Mac"),el("p","hint","Colle cette ligne dans un terminal de l'appareil."),copyRow(d.command),
        el("h4","","Un autre PC"),el("p","hint","Ouvre Atlas dessus : il apparaît dans « Mes autres PC », et tu l'invites d'un clic."),button("Mes autres PC",()=>$("parc-pcs").click(),"primary"),el("p","hint","S'il n'apparaît pas, colle cette invitation dans « Mini-datacenter », « Prêter ce PC à un autre Atlas »."),copyRow(d.invitation),...(d.public?[el("p","warning-text","Windows classe le réseau de ce PC en « Public » et peut bloquer la liaison. "+(d.away?"Garde Tailscale allumé sur les deux PC : la liaison passe alors par lui.":"Installe Tailscale sur les deux PC, avec le même compte, puis refais une invitation."))]:[]),more,count);
      box.replaceChildren(text);box.classList.remove("hidden");
      clearInterval(left);const tick=()=>{const s=Math.max(0,Math.round(d.until-Date.now()/1000));count.textContent=s?"Valable encore "+Math.floor(s/60)+" min "+String(s%60).padStart(2,"0")+" s, pour un seul appareil.":"Invitation expirée.";if(!s)clearInterval(left)};tick();left=setInterval(tick,1000);
    }catch(e){say(e.message)}
  }
  async function find(){
    say("Recherche…");try{
      const d=await call("decouvrir"),box=$("parc-found");box.classList.remove("hidden");say("");
      box.replaceChildren(...(d.found.length?d.found.map(f=>noteItem(f.name||"Appareil sans nom",[f.ip,f.system,f.via,f.online?"":"éteint"].filter(Boolean).join(" · "))):[]),el("p","hint",d.found.length?"Ces appareils ne sont pas encore reliés. Appuie sur « Ajouter un appareil », puis suis les étapes sur l'un d'eux.":"Ce PC ne connaît aucun autre appareil pour l'instant. Appuie sur « Ajouter un appareil »."));
    }catch(e){say(e.message)}
  }
  function limits(d){
    const box=el("details"),grid=el("div","parc-limits"),L=d.limits||{},E=d.effective||{},fields={};box.dataset.key=d.id;
    box.append(el("summary","","Configurer les ressources autorisées"));
    const number=(k,label,hint,max,step=1)=>{const l=el("label","field",label),i=el("input");i.type="number";i.min=0;i.max=max;i.step=step;i.value=L[k]??(k==="batterie"?30:0);i.title=hint;l.append(i);grid.append(l);fields[k]=()=>Number(i.value)};
    number("coeurs","Cœurs prêtés (0 : automatique)","Automatique suit la puissance choisie au-dessus",512);if(!d.page){number("ram","Mémoire prêtée, en Gio (0 : automatique)","Automatique garde au moins 30 % de la mémoire libre",4096,.5)}
    number("chaleur","Température maximale, en °C (0 : automatique)","Au-delà, l'appareil s'arrête tout seul",110);number("batterie","Batterie minimale, en %","En dessous, l'appareil s'arrête s'il n'est pas branché",100);box.append(grid);
    const check=(k,label,on)=>{const l=el("label","memory-toggle"),c=el("input");c.type="checkbox";c.checked=on;l.append(c," "+label);box.append(l);fields[k]=()=>c.checked};
    if(!d.page){const s=rhythmField(L.libre?"absent":L.rythme);box.append(s);fields.rythme=()=>s.value}check("secteur","Seulement pendant la charge",!!L.secteur);check("taches","Accepter les petits calculs",L.taches!==false);check("ia","Faire tourner une petite IA",L.ia!==false);if(!d.page)check("partage","Prêter sa mémoire à une IA répartie",L.partage!==false);
    const bar=el("div","button-row"),name=el("input");name.value=d.name;name.maxLength=40;name.setAttribute("aria-label","Nom de l'appareil");
    bar.append(name,button("Enregistrer",()=>{document.activeElement?.blur();seen["parc-devices"]="";return act("appareil",{id:d.id,name:name.value,limits:Object.fromEntries(Object.entries(fields).map(([k,f])=>[k,f()]))},"Limites enregistrées. L'appareil les applique dans quelques secondes.")()},"primary"));
    if(!d.page&&d.info.engine&&data.ai){const s=el("select");s.setAttribute("aria-label","Petite IA à installer");s.append(...data.ai.map(a=>new Option(a.name+" ("+num(a.gb,1)+" Go)",a.name)));bar.append(s,button("Installer cette IA",act("ia",{id:d.id,get name(){return s.value}},"L'installation se fait sur l'appareil, en arrière-plan."),"secondary"))}
    bar.append(button("Retirer l'appareil",()=>{if(confirm("Retirer « "+d.name+" » ? Il perd l'accès tout de suite."))act("retirer",{id:d.id})()},"secondary danger"));box.append(bar);return box;
  }
  function device(d){
    const c=el("section","parc-device"+(d.online?"":" away")),head=el("div","parc-device-head"),i=d.info,l=d.live,b=l.battery||{},g=(l.gpus||[])[0]||(i.gpus||[])[0];
    head.append(el("strong","",d.name),el("small","",KIND[i.kind]||""),el("span","pill"+(!d.online||d.blocked?" off":d.state==="calcule"||d.state==="prête sa mémoire"?" loaded":" tested"),d.state));c.append(head);
    c.append(el("small","",[i.model,i.cpu,plural(i.cores||1,"cœur"),(i.gpus||[]).map(x=>x.name).join(", "),(i.npus||[]).length?i.npus.join(", ")+" (non utilisée)":"",i.system&&i.system+(i.machine?" "+i.machine:"")].filter(Boolean).join(" · ")));
    const f=el("div","parc-facts");
    f.append(fact("Puissance mesurée",d.power==null?"Pas encore mesurée":d.power+" % de ce PC"));if(d.nn_power)f.append(fact("Petits réseaux",num(d.nn_power)+" exemples/s"));
    if(d.online){
      if(l.cpu!=null)f.append(fact("Processeur",num(l.cpu)+" %",l.cpu));
      if(l.atlas!=null)f.append(fact("Processeur utilisé par Atlas",num(l.atlas)+" %",l.atlas));
      if(l.ram)f.append(fact("RAM libre",gib(l.ram_free)+" sur "+gib(l.ram),100-l.ram_free*100/l.ram));
      if(g?.vram)f.append(fact("VRAM libre",(g.vram_free==null?"–":gib(g.vram_free))+" sur "+gib(g.vram),g.vram_free==null?null:100-g.vram_free*100/g.vram));if(g?.load!=null)f.append(fact("Carte graphique",num(g.load)+" %",g.load));
      if(l.allure!=null)f.append(fact("Allure du calcul",num(l.allure)+" %",l.allure));if(l.carte)f.append(fact("Entraînement","sur la carte graphique"));f.append(fact("Température",l.temp?num(l.temp)+" °C":b.temp?num(b.temp)+" °C (batterie)":"Non lisible"));if(b.present)f.append(fact("Batterie",num(b.percent)+" %"+(b.plugged?", en charge":""),b.percent));
      f.append(fact("Puissance électrique",num(d.watts)+" W"+(d.watts_measured?" mesurés":" en plein calcul, estimés")));
    }
    const n=d.bench.reseau_pc;if(n?.latence)f.append(fact("Réseau vers ce PC",num(n.latence,1)+" ms"+(n.envoi?", "+num(Math.min(n.envoi,n.reception||n.envoi))+" Mbit/s":"")));
    if(d.ia)f.append(fact("Sa petite IA",d.ia+(d.ia_speed?", "+num(d.ia_speed,1)+" tokens/s":"")));c.append(f);
    const mine=d.limits?.puissance||0,real=d.effective?.puissance||0;c.append(powerSlider(mine||real||50,d.id==="pc"?"Part de ce PC pour les petits calculs":"Puissance prêtée au plus",v=>{document.activeElement?.blur();seen["parc-devices"]="";act("appareil",{id:d.id,limits:{puissance:v}},"Puissance réglée. L'appareil l'applique dans quelques secondes.")()}));
    if(mine&&real&&real<mine)c.append(el("small","","Limitée à "+real+" % sur l'appareil lui-même : le réglage le plus bas gagne."));if(d.end)c.append(el("small","","Prêt éphémère, jusqu'au "+when(d.end)+"."));
    if(l.error)c.append(el("small","warning-text",l.error));if(d.id!=="pc")c.append(limits(d));return c;
  }
  function table(head,rows){const s=el("div","parc-scroll"),t=el("table","parc-table"),h=el("tr");h.append(...head.map(([x,n])=>el("th",n?"num":"",x)));t.append(h);for(const r of rows){const tr=el("tr",r.best?"best":"");tr.append(...r.cells.map((x,i)=>el("td",head[i][1]?"num":"",x)));t.append(tr)}s.append(t);return s}
  function active(a){
    const total=a.parts.reduce((s,p)=>s+p.weights+p.cache,0)||1,bar=el("div","parc-split"),out=[el("p","","« "+short(a.source)+" » ("+gib(a.gib)+") : "+a.label+(a.degraded?". Un appareil manque : Atlas reprendra la meilleure répartition à son retour.":".")+(a.loaded?" Chargée en ce moment.":" Elle se charge à ta première question."))];
    if(a.parts.length){a.parts.forEach((p,i)=>{const x=el("div","",p.label);x.style.background=COLORS[i%COLORS.length];x.style.flex=String(Math.max(.04,(p.weights+p.cache)/total));x.title=p.label+" : "+num(p.weights)+" Mio de l'IA, "+num(p.cache)+" Mio de mémoire de conversation";bar.append(x)});
      out.push(bar,el("p","hint",a.parts.map(p=>p.label+" : "+num(p.weights)+" Mio de l'IA et "+num(p.cache)+" Mio de mémoire de conversation").join(". ")+"."))}
    const row=el("div","button-row");row.append(button("L'utiliser dans le chat",async()=>{await refreshStatus();$("model").value=a.name;$("model").dispatchEvent(new Event("change"));$("parc-dialog").close()},"primary"));out.push(row);return out;
  }
  function results(){
    const r=data.results[$("parc-model").value];if(!r)return[];
    const good=r.rows.filter(x=>!x.error),alone=good.find(x=>x.id==="local"),mine=data.strategy.active?.label;
    return[el("h4","","Essais réels du "+when(r.at)),table([["Façon de faire"],["Écriture",1],["Lecture",1],["Premier mot",1],["Consommation",1]],r.rows.map(x=>({best:!x.error&&x.label===mine,cells:x.error?[x.label+" : "+x.error,"–","–","–","–"]:[x.label,num(x.ecriture,1)+" tok/s",num(x.lecture)+" tok/s",num(x.attente_ms)+" ms",num(x.watts)+" W"+(x.watts_measured?"":" estimés")]}))),
      ...(alone&&good.some(x=>x.devices.length)&&good.filter(x=>x.devices.length).every(x=>x.ecriture<=alone.ecriture)?[el("p","hint","Ici, les appareils ralentissent cette IA : elle tient déjà sur ce PC. Ils servent surtout pour une IA trop grosse, ou pour les tâches de fond.")]:[])];
  }
  const duration=s=>{s=Math.max(0,Math.round(s||0));return s>=3600?Math.floor(s/3600)+" h "+Math.floor(s%3600/60)+" min":s>=60?Math.floor(s/60)+" min "+s%60+" s":s+" s"};
  let savingLearning=false;
  function report(r){
    if(!r)return[];const total=r.work.reduce((s,w)=>s+w.secondes,0);
    return[el("p","","« "+r.title+" » : "+num(r.sealed*100,1)+" % de réussite sur des exemples jamais vus. "+r.verdict),el("p","hint",r.network+", "+num(r.params)+" paramètres. "+num(r.seconds)+" s au total, pour "+num(total)+" s de calcul cumulé."),
      ...(r.cycles?[el("p","hint",num(r.cycles)+" cycle(s) ×"+r.multiplier+" · "+num(r.completed)+" / "+num(r.units)+" étapes effectuées.")]:[]),
      table([["Appareil"],["Entraînements",1],["Exemples",1],["Calcul",1]],r.work.map(w=>({cells:[w.name,num(w.taches),num(w.exemples),num(w.secondes)+" s"]})))];
  }
  function draw(d){
    data=d;const s=d.sum,a=d.strategy.active,away=d.devices.length-1;
    $("parc-count").textContent=s.count;$("parc-count").classList.toggle("hidden",!d.on||!away);
    $("parc-state").textContent=d.on?"En marche":"Arrêté";$("parc-state").classList.toggle("off",!d.on);$("parc-on").textContent=d.on?"Tout éteindre":"Démarrer";$("parc-on").classList.toggle("primary",!d.on);$("parc-on").classList.toggle("secondary",d.on);
    $("parc-on").title=d.on?"Ferme la porte des appareils. Ils restent reliés pour la prochaine fois":"Ouvre la porte chiffrée des appareils, sur ton réseau seulement";
    const m=(t,v,n)=>{const x=el("div","metric");x.append(el("span","",t),el("strong","",v),el("small","",n));return x},speed=d.speed;
    part("parc-sum",[s,speed,a?.ecriture],()=>[m("Appareils présents",num(s.count),"sur "+plural(d.devices.length,"connu")),m("Puissance mesurée",s.power?num(s.power)+" %":"–",s.power?"100 % : ce PC seul"+(s.unmeasured?", "+plural(s.unmeasured,"appareil")+" à mesurer":""):"Appuie sur « Tester »"),
      m("RAM libre",gib(s.ram_free),"sur "+gib(s.ram)+" au total"),m("VRAM libre",s.vram?gib(s.vram_free):"–",s.vram?"sur "+gib(s.vram)+" au total":"Aucune carte graphique lisible"),m("Vitesse du chat",speed?num(speed.tokens_per_sec,1):"–",speed?"tokens par seconde, dernière réponse":"tokens par seconde"),m("Électricité",num(s.watts)+" W",s.watts_measured?"mesurés":"en plein calcul, estimés")]);
    options("parc-mode",Object.entries(d.modes),d.mode);$("parc-mode-text").textContent=MODE[d.mode];
    const models=d.models.map(x=>[x.name,short(x.name)+" ("+num(x.gb,1)+" Go)"]);options("parc-model",models.length?models:[["","Aucune IA installée"]]);if(a&&!seen.model){$("parc-model").value=a.source;seen.model=1}
    const busy=d.strategy.running;for(const id of["parc-optimize","parc-start"])$(id).disabled=busy||!models.length;$("parc-end").classList.toggle("hidden",!a&&!busy);$("parc-progress").classList.toggle("hidden",!busy);$("parc-progress").value=d.strategy.progress;
    $("parc-strategy").textContent=d.strategy.error||(busy||d.strategy.message&&!a?d.strategy.message:"");$("parc-strategy").classList.toggle("warning-text",!!d.strategy.error);
    part("parc-active",a,()=>a?active(a):[]);part("parc-results",[d.results,$("parc-model").value,a?.label],results);
    const idle=new Set(d.phones.map(p=>"tel-"+p.id));
    part("parc-devices",[d.devices,d.nodes,d.phones],()=>[device(d.devices[0]),...d.phones.map(phone),...d.devices.slice(1).filter(x=>!idle.has(x.id)).map(device),...d.nodes.map(n=>noteItem(n.name,"Machine inscrite à la main dans « Réseau de calcul » : elle garde ses propres réglages."))]);
    const L=d.learning;options("parc-task",Object.entries(L.tasks));options("parc-how",Object.entries(L.hows));$("parc-learn").disabled=L.running||!Object.keys(L.tasks).length;$("parc-learn-progress").classList.toggle("hidden",!L.running&&!L.outcome);$("parc-learn-progress").value=L.progress;
    $("parc-learn-stop").classList.toggle("hidden",!L.running);
    for(const id of ["parc-cycles","parc-multiplier","parc-task","parc-how"])$(id).disabled=L.running;
    if(!savingLearning&&L.settings){
      if(document.activeElement!==$("parc-cycles"))$("parc-cycles").value=L.settings.cycles;
      if(document.activeElement!==$("parc-multiplier"))$("parc-multiplier").value=L.settings.multiplier;
      $("parc-learn-auto").checked=L.settings.on_connect;
    }
    $("parc-learn-text").textContent=L.error||(L.message||"")+(L.running?" · "+num(L.progress*100,1)+" % · "+num(L.completed)+" / "+num(L.units)+" étapes · "+duration(L.elapsed)+(L.remaining!=null?" · reste estimé "+duration(L.remaining):""):"");$("parc-learn-text").classList.toggle("warning-text",!!L.error);part("parc-report",L.report,()=>report(L.report));
    const who=i=>d.devices.find(x=>x.id===i)?.name||"";
    part("parc-tasks",d.tasks,()=>d.tasks.rows.length?d.tasks.rows.slice(0,20).map(t=>noteItem(t.label,t.state==="encours"?who(t.device)+", "+num(t.progress*100)+" %"+(t.reason?" · "+t.reason:""):"En attente"+(t.error?" : "+t.error:""))):[el("p","hint","Aucune tâche en cours."),...d.tasks.done.slice(0,5).map(t=>noteItem(t.label,(who(t.device)+" · "+({fait:"fait en "+num(t.seconds,1)+" s",echec:"raté : "+t.error,annule:"annulée"}[t.state])).replace(/^ · /,"")))]);
    part("parc-journal",d.journal,()=>d.journal.map(j=>el("p","hint",when(j.at)+" · "+j.text)));$("parc-small").checked=d.petites;$("parc-auto").checked=d.auto;
    const j=d.joined;$("parc-join-text").textContent=j?"Ce PC aide l'Atlas de "+j.host+(j.running?".":", mais il est arrêté. Rouvre Atlas pour reprendre."):"";$("parc-leave").classList.toggle("hidden",!j);$("parc-join").classList.toggle("hidden",!!j);$("parc-invitation").closest("label").classList.toggle("hidden",!!j);
    if(d.invited&&d.invited!==invited&&!$("parc-invite").classList.contains("hidden")){invited=d.invited;$("parc-invite").classList.add("hidden");clearInterval(left);say("« "+who(d.invited)+" » est relié. Atlas le mesure en ce moment.")}
    if(d.error)say(d.error);
  }
  $("parc-on").onclick=async()=>{if(data?.on&&!confirm("Éteindre le mini-datacenter ? Les calculs en cours s'arrêtent, les appareils restent reliés."))return;$("parc-invite").classList.add("hidden");await act("marche",{on:!data?.on})()};
  $("parc-add").onclick=invite;$("parc-find").onclick=find;$("parc-bench").onclick=act("mesurer",{},"Mesure lancée : elle dure quelques secondes par appareil.");$("parc-stop").onclick=act("arreter",{},"Tout calcul est arrêté.");
  $("parc-mode").onchange=()=>act("mode",{mode:$("parc-mode").value})();$("parc-model").onchange=()=>{if(data)draw(data)};$("parc-auto").onchange=()=>act("auto",{on:$("parc-auto").checked})();$("parc-small").onchange=()=>act("petites",{on:$("parc-small").checked})();
  const launch=quick=>async()=>{say("");try{if(!data.on)draw(await call("marche",{on:true}));draw(await call("optimiser",{model:$("parc-model").value,quick}))}catch(e){$("parc-strategy").textContent=e.message;$("parc-strategy").classList.add("warning-text")}};
  $("parc-optimize").onclick=launch(false);$("parc-start").onclick=launch(true);$("parc-end").onclick=act("fin",{});
  const learningSettings=()=>({cycles:Number($("parc-cycles").value),multiplier:Number($("parc-multiplier").value),on_connect:$("parc-learn-auto").checked});
  const saveLearning=async()=>{if(!$("parc-cycles").reportValidity())return;savingLearning=true;try{const result=await call("apprendre-reglages",learningSettings());savingLearning=false;draw(result)}catch(e){$("parc-learn-text").textContent=e.message}finally{savingLearning=false}};
  for(const id of ["parc-cycles","parc-multiplier","parc-learn-auto"])$(id).onchange=saveLearning;
  $("parc-learn").onclick=async()=>{if(!$("parc-cycles").reportValidity())return;try{draw(await call("apprendre",{task:$("parc-task").value,how:$("parc-how").value,...learningSettings()}))}catch(e){$("parc-learn-text").textContent=e.message}};
  $("parc-learn-stop").onclick=act("apprendre-arreter",{});
  $("parc-join").onclick=async()=>{const b=$("parc-join");b.disabled=true;$("parc-join-text").textContent="Connexion à l'autre PC…";try{const d=await call("rejoindre",{invitation:$("parc-invitation").value});$("parc-invitation").value="";draw(d)}catch(e){$("parc-join-text").textContent=e.message}finally{b.disabled=false}};
  $("parc-leave").onclick=act("quitter",{});
  const load=async()=>draw(await call(""));
  $("parc-open").onclick=async()=>{$("parc-dialog").showModal();try{await load()}catch(e){dialogError(e)}clearInterval(timer);timer=setInterval(()=>{if(!$("parc-dialog").open){clearInterval(timer);clearInterval(left);return}load().catch(()=>{})},2000)};
})();
