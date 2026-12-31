"use strict";
// Mes autres PC (v0.63.0) : inviter d'un clic, accepter pour un temps ou pour toujours, doser la puissance. Utilise app.js et agent.js ($, el, button, api, noteItem, when).
/** Curseur de 10 à 100 %. ``done(valeur)`` est appelé quand la personne le lâche. */
function powerSlider(value,label,done){
  const box=el("label","power"),head=el("span","power-head"),out=el("output","",value+" %"),i=el("input");
  i.type="range";i.min=10;i.max=100;i.step=5;i.value=value;i.setAttribute("aria-valuetext",value+" %");i.title="Glisse pour choisir la part de cet appareil qu'Atlas peut utiliser au plus";
  const show=()=>{out.textContent=i.value+" %";i.setAttribute("aria-valuetext",i.value+" %");box.style.setProperty("--part",(i.value-10)/90*100+"%")};
  i.oninput=show;if(done)i.onchange=()=>done(Number(i.value));show();head.append(el("span","",label),out);box.append(head,i);box.input=i;return box;
}
/** Ce que fait une machine prêtée quand la personne s'en sert. ``value`` : malin par défaut. */
function rhythmField(value,done){
  const box=el("label","field","Quand tu te sers de cette machine"),s=el("select");s.title="Bouger la souris n'arrête rien, sauf avec « Attendre que je parte »";
  s.append(new Option("Intelligent : baisse si un jeu ou un logiciel en a besoin","malin"),new Option("Toujours à fond : ne baisse pas","fond"),new Option("Attendre que je parte (2 minutes de calme)","absent"));
  s.value=["fond","absent"].includes(value)?value:"malin";if(done)s.onchange=()=>done(s.value);box.append(s);Object.defineProperty(box,"value",{get:()=>s.value});return box;
}
/** Interrupteur Activé / Désactivé. */
function onSwitch(on,title,done){const l=el("label","brick-switch"),i=el("input"),t=el("span","",on?"Activé":"Désactivé");i.type="checkbox";i.checked=on;l.title=title;i.onchange=()=>{i.disabled=true;done(i.checked)};l.append(i,t);return l}
(()=>{
  const WHAT={reseau:["réseau","réseaux"],exercice:["exercice","exercices"],page:["page lue","pages lues"],fiche:["paquet de fiches","paquets de fiches"],methode:["résumé de projet","résumés de projets"],lecon:["leçon","leçons"],correction:["correction","corrections"],souvenir:["souvenir","souvenirs"],skill:["skill ou agent","skills ou agents"],note:["note","notes"],document:["document","documents"],lexique:["lien du lexique","liens du lexique"]};
  const TIME={0:"Toujours, à chaque ouverture d'Atlas"},call=(path,body)=>api("/api/parc/"+path,body);
  const STATE={sans:"Allumé, mais Atlas n'y est pas ouvert, ou sa version est trop ancienne.",ancien:"Son Atlas n'a pas la même version : mets-le à jour."};
  let data=null,busy=false,asking="",slider=null,lent="",drawn="",links="",kinds=[],asked=null;const later=new Set();
  const relay=$("pc-relay-box");             // déplacée dans « Ce que ce PC prête » quand il prête
  const say=t=>{$("pc-feedback").textContent=t||""};
  const act=(path,body)=>async()=>{say("");try{await call(path,body)}catch(e){say(e.message)}drawn="";await poll()};
  function end(t){return t?"jusqu'au "+when(t):"à chaque fois qu'Atlas y est ouvert"}
  function row(m){
    const out=data.outgoing,mine=out&&out.ip===m.ip&&["appel","attente","liaison"].includes(out.state),c=el("div","pc-row"),t=el("div");
    const text=!m.online?"Éteint, ou Tailscale y est coupé.":m.device?"Il prête déjà sa puissance à ce PC.":m.helps?"Ce PC lui prête sa puissance.":m.state==="atlas"?"Atlas y est ouvert, prêt à recevoir une invitation.":STATE[m.state]||"Atlas l'interroge…";
    t.append(el("strong","",m.name),el("small","",[m.system,m.via,m.state==="atlas"&&"Atlas "+m.version].filter(Boolean).join(" · ")),el("p","hint",text));c.append(t);
    if(m.state==="atlas"&&!m.device&&!m.helps&&!mine){const b=button("Inviter",act("inviter-pc",{ip:m.ip}),"primary");b.title="Affiche une demande sur ce PC. Rien n'est prêté sans un accord là-bas";b.disabled=!!out&&["appel","attente","liaison"].includes(out.state);c.append(b)}
    return c;
  }
  const amount=x=>Object.entries(x||{}).map(([k,n])=>n+" "+(WHAT[k]||[k,k])[n>1?1:0]).join(", ");
  /** Ce qui se partage vraiment avec ce PC, dans chaque sens : il faut les deux accords. */
  function flows(p){
    const name=list=>list.map(id=>kinds.find(k=>k.id===id)?.nom.toLowerCase()).filter(Boolean).join(", ")||"rien",o=p.autre,c=p.choix;
    if(!c.repondu&&!c.donne.length&&!c.recoit.length)return[el("p","hint","Rien n'est partagé : tu n'as pas encore répondu.")];
    if(!o)return[el("p","hint","L'autre PC n'a pas encore donné son choix.")];
    return[el("p","hint","Ce PC donne : "+name(c.donne.filter(x=>o.recoit.includes(x)))+"."),el("p","hint","Ce PC reçoit : "+name(c.recoit.filter(x=>o.donne.includes(x)))+"."),...(o.repondu?[]:[el("p","hint","Il manque encore la réponse de l'autre PC.")])];
  }
  /** Un PC relié : présent ou non, activé ou non, et ce qui se partage avec lui. */
  function linked(p){
    const c=el("div","pc-row pc-link"),t=el("div"),got=amount(p.recu),given=amount(p.donne);
    t.append(el("strong","",p.nom),el("small","",(p.id==="chez"?"Ce PC lui prête sa puissance":"Il prête sa puissance à ce PC")+(p.fin?", "+end(p.fin):"")),
      el("p","hint",!p.present?"Éteint, ou Atlas n'y est pas ouvert. Il se reconnectera tout seul.":p.active?"Connecté.":"Connecté, mais désactivé : il ne travaille pas."));
    if(p.texte)t.append(el("p","hint",p.texte));
    if(got||given)t.append(el("small","",[got&&"Reçu : "+got,given&&"Donné : "+given].filter(Boolean).join(". ")+"."));
    t.append(...flows(p));if(p.reste)t.append(el("small","","En cours : encore "+p.reste.toLocaleString("fr-FR")+" élément"+(p.reste>1?"s":"")+"."));
    const row=el("div","button-row"),pick=button("Choisir ce qui est partagé",()=>ask(p),p.choix.repondu?"secondary":"primary");pick.title="Ce que ce PC donne à « "+p.nom+" », et ce qu'il en reçoit";row.append(pick);
    if(p.ici){const b=button("Retirer ce qui vient de ce PC ("+p.ici.toLocaleString("fr-FR")+")",()=>{if(confirm("Retirer d'ici tout ce qui vient de « "+p.nom+" » ? Ce PC n'en recevra plus rien. L'autre PC garde tout, et ce que tu as modifié ici reste."))act("savoir-retirer",{id:p.id})()},"secondary danger");row.append(b)}
    const side=el("div","pc-side");side.append(onSwitch(p.active,"Désactivé, ce PC garde sa place et sa liaison, mais ne travaille plus",on=>act("activer",{id:p.id,on})()),
      button("Retirer",()=>{if(confirm("Retirer « "+p.nom+" » ? Pour le relier de nouveau, il faudra une invitation. Pour une pause, utilise plutôt l'interrupteur."))act(p.id==="chez"?"quitter":"retirer",{id:p.id})()},"secondary danger"));
    c.append(t,side,row);return c;
  }
  function drawLinks(d){
    const key=JSON.stringify(d.savoir);if(key===links)return;links=key;kinds=d.savoir.types;
    for(const id of ["pc-linked","cluster-linked"])$(id).replaceChildren(...(d.savoir.liens.length?d.savoir.liens.map(linked):[el("p","hint","Aucun PC relié pour l'instant.")]));
    $("pc-versions").classList.toggle("hidden",!d.savoir.remplacees);$("pc-versions-open").textContent="Versions remplacées ("+d.savoir.remplacees+")";
  }
  /** Les deux questions du partage : ce que ce PC donne, ce qu'il reçoit. Rien ne part sans l'accord des deux PC. */
  function ask(p){
    asked=p;const first=!p.choix.repondu,c=p.choix,list=$("share-types");$("share-who").textContent=first?"Veux-tu partager avec « "+p.nom+" » ?":"Partage avec « "+p.nom+" »";
    $("share-text").textContent=p.autre&&!p.autre.repondu?"« "+p.nom+" » n'a pas encore répondu : il a la même question à l'écran.":"";$("share-error").textContent="";
    list.replaceChildren(...kinds.filter(k=>p.types.includes(k.id)).map(k=>{
      const row=el("div","share-row"),t=el("div");t.append(el("strong","",k.nom+(k.prive?" (privé)":"")),el("small","",k.aide));row.append(t);
      for(const [key,label] of [["donne","Donner"],["recoit","Recevoir"]]){const l=el("label","share-check"),i=el("input");i.type="checkbox";i.dataset.type=k.id;i.dataset.sens=key;i.checked=first?!k.prive:c[key].includes(k.id);i.setAttribute("aria-label",label+" : "+k.nom);l.append(i,label);row.append(l)}
      if(k.prive){const s=el("select","share-onward"),i=row.querySelector("[data-sens=donne]"),show=()=>s.classList.toggle("hidden",!i.checked);s.append(new Option("Seulement pour ce PC",""),new Option("Pour tous mes PC reliés","1"));s.value=c.partout.includes(k.id)?"1":"";s.dataset.partout=k.id;s.title="« "+p.nom+" » peut-il le transmettre aux autres PC reliés ?";s.setAttribute("aria-label",k.nom+" : jusqu'où");i.onchange=show;show();row.append(s)}
      return row}));
    $("share-later").textContent=first?"Plus tard":"Annuler";$("share-later").title=first?"Atlas reposera la question à la prochaine ouverture":"Garde le choix actuel";if(!$("share-dialog").open)$("share-dialog").showModal();
  }
  const reply=none=>async()=>{
    const box=$("share-types"),on=key=>none?[]:[...box.querySelectorAll("[data-sens="+key+"]")].filter(i=>i.checked).map(i=>i.dataset.type),onward=none?[]:[...box.querySelectorAll("[data-partout]")].filter(s=>s.value).map(s=>s.dataset.partout);
    try{await call("savoir",{id:asked.id,choix:{donne:on("donne"),recoit:on("recoit"),partout:onward}});later.add(asked.id);$("share-dialog").close();links="";await poll()}catch(e){$("share-error").textContent=e.message}
  };
  $("share-yes").onclick=reply(false);$("share-no").onclick=reply(true);$("share-later").onclick=()=>$("share-dialog").close();
  $("share-dialog").addEventListener("close",()=>{if(asked)later.add(asked.id);asked=null});
  /** Versions remplacées par celles d'un autre PC : chacune peut être reprise. */
  async function versions(d){
    try{d=d||await call("versions");$("versions-list").replaceChildren(...(d.versions.length?d.versions.map(v=>{const r=el("div","pc-row"),t=el("div"),b=button("Reprendre",async()=>{b.disabled=true;try{await versions(await call("version-reprendre",{version:v.id}))}catch(e){$("versions-text").textContent=e.message;b.disabled=false}},"secondary");
      b.title="Cette version redevient la bonne, ici et sur les PC avec qui elle est partagée";t.append(el("strong","",v.titre),el("small","",v.type+" · remplacée le "+when(v.quand)+" par "+v.de));r.append(t,b);return r}):[el("p","hint","Aucune version remplacée.")]))}catch(e){$("versions-text").textContent=e.message}
  }
  $("pc-versions-open").onclick=()=>{$("versions-text").textContent="";$("versions-dialog").showModal();versions()};
  function going(o){
    if(!o)return[];const wait=["appel","attente"].includes(o.state),box=el("div","pc-going"+(o.state==="relie"?" ok":["refus","echec"].includes(o.state)?" bad":""));
    if(o.state==="attente")box.append(el("p","","Sur « "+o.name+" », vérifie que ce code est le même, puis accepte."),el("strong","pc-code",o.code));
    else box.append(el("p","",o.text||(o.state==="liaison"?"Accepté. Liaison en cours…":"Appel de « "+o.name+" »…")));
    box.append(button(wait?"Annuler":"Fermer",act("annuler-invitation",{}),"secondary"));return[box];
  }
  function draw(){
    drawLinks(data);
    const d=data,key=JSON.stringify([d.machines,d.outgoing,d.on,d.home,d.error,d.tailscale]);
    if(key!==drawn){
      drawn=key;const rows=(d.machines||[]).map(row);
      $("pc-machines").replaceChildren(...going(d.outgoing),...(rows.length?rows:[el("p","hint",d.tailscale||d.home?"Aucun autre PC trouvé. Ouvre Atlas sur l'autre PC : il apparaît ici en moins de 30 secondes.":"Allume Tailscale sur les deux PC avec le même compte, ou coche « Aussi sur le réseau de la maison » sur les deux.")]));
      $("pc-bell").checked=d.on;$("pc-home").checked=d.home;$("pc-home").disabled=!d.on;$("pc-error").textContent=d.error;$("pc-error").classList.toggle("hidden",!d.error);
    }
    const j=d.joined,k=JSON.stringify(j);if(k===lent||$("pc-lent").contains(document.activeElement)&&document.activeElement.type==="range")return;lent=k;
    if(!j){$("pc-lent").replaceChildren(el("p","hint","Ce PC ne prête rien en ce moment."));return}
    const free=rhythmField(j.limits.rythme,v=>act("preter",{limits:{rythme:v}})());
    const go=relay.querySelector("input");go.checked=j.relay.on;go.onchange=()=>act("preter",{releve:go.checked})();relay.classList.remove("hidden");
    $("pc-lent").replaceChildren(el("p","","Ce PC prête sa puissance à « "+(j.to||j.host)+" », "+(j.end?end(j.end):"à chaque fois qu'Atlas est ouvert ici")+"."+(j.running?"":state.status?.paused?" Tout est arrêté : appuie sur « Reprendre » pour le relancer.":" Le prêt est arrêté : rouvre Atlas pour reprendre.")),
      powerSlider(j.limits.puissance||50,"Puissance prêtée au plus",v=>act("preter",{limits:{puissance:v}})()),free,...(j.end?[]:[relay]),...(j.relay.text?[el("p","hint",j.relay.text)]:[]),button("Ne plus prêter ce PC",act("quitter",{}),"secondary danger"));
  }
  /** Une demande vient d'arriver : elle s'affiche par-dessus tout le reste. */
  function incoming(i){
    const dialog=$("bell-dialog");
    if(!i){if(dialog.open)dialog.close();asking="";return}
    const waiting=i.state==="attente";$("bell-yes").disabled=$("bell-no").disabled=!waiting;$("bell-text").textContent=waiting?"":"Accepté. Liaison en cours…";
    if(asking===i.code)return;asking=i.code;
    $("bell-who").textContent="« "+i.name+" » demande la puissance de ce PC";$("bell-code").textContent=i.code;
    $("bell-from").textContent=i.mine?"Il est dans ton compte Tailscale.":"Il est sur ton réseau local. Accepte seulement si le même code s'affiche sur son écran.";
    slider=powerSlider(50,"Puissance maximum à prêter");$("bell-power").replaceChildren(slider);$("bell-free").replaceChildren(rhythmField("malin"));$("bell-time").value="4";
    if(!dialog.open)dialog.showModal();
  }
  const answer=ok=>async()=>{
    $("bell-text").textContent="";try{incoming((await call("repondre",ok?{ok,hours:Number($("bell-time").value),limits:{puissance:Number(slider.input.value),rythme:$("bell-free").firstElementChild.value}}:{ok})).incoming)}catch(e){$("bell-text").textContent=e.message}
  };
  async function poll(){
    if(busy)return;busy=true;
    try{const open=$("pc-dialog").open||$("cluster-dialog").open,d=await call("sonnette"+(open?"?pc=1":""));incoming(d.incoming);if(open){data=d;draw()}kinds=d.types;const next=d.partages.find(p=>!later.has(p.id));if(next&&!document.querySelector("dialog[open]:not(#pc-dialog)"))ask(next)}catch{}finally{busy=false}
  }
  $("bell-yes").onclick=answer(true);$("bell-no").onclick=answer(false);
  $("bell-dialog").addEventListener("cancel",e=>{e.preventDefault();$("bell-no").click()});
  for(const [id,key] of [["pc-bell","on"],["pc-home","maison"]])$(id).onchange=()=>act("sonnette",{[key]:$(id).checked})();
  for(const id of ["pcs-open","core-pcs","parc-pcs","cluster-pcs"])$(id).onclick=()=>{for(const x of ["core-dialog","parc-dialog","cluster-dialog"])if($(x).open)$(x).close();drawn=lent=links="";say("");$("pc-dialog").showModal();poll()};
  $("bell-time").append(...[1,4,12,24].map(h=>new Option("Pendant "+(h===1?"1 heure":h+" heures"),h)),new Option(TIME[0],0));
  document.addEventListener("pc-list",()=>{links="";poll()});
  poll();setInterval(poll,3000);
})();
