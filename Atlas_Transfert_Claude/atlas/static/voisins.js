"use strict";
// Mes autres PC (v0.63.0) : inviter d'un clic, accepter pour un temps ou pour toujours, doser la puissance. Utilise app.js et agent.js ($, el, button, api, noteItem, when).
/** Curseur de 10 à 100 %. ``done(valeur)`` est appelé quand la personne le lâche. */
function powerSlider(value,label,done){
  const box=el("label","power"),head=el("span","power-head"),out=el("output","",value+" %"),i=el("input");
  i.type="range";i.min=10;i.max=100;i.step=5;i.value=value;i.setAttribute("aria-valuetext",value+" %");i.title="Glisse pour choisir la part de cet appareil qu'Atlas peut utiliser au plus";
  const show=()=>{out.textContent=i.value+" %";i.setAttribute("aria-valuetext",i.value+" %");box.style.setProperty("--part",(i.value-10)/90*100+"%")};
  i.oninput=show;if(done)i.onchange=()=>done(Number(i.value));show();head.append(el("span","",label),out);box.append(head,i);box.input=i;return box;
}
/** Interrupteur Activé / Désactivé. */
function onSwitch(on,title,done){const l=el("label","brick-switch"),i=el("input"),t=el("span","",on?"Activé":"Désactivé");i.type="checkbox";i.checked=on;l.title=title;i.onchange=()=>{i.disabled=true;done(i.checked)};l.append(i,t);return l}
(()=>{
  const WHAT={reseau:["réseau","réseaux"],exercice:["exercice","exercices"],page:["page lue","pages lues"],fiche:["paquet de fiches","paquets de fiches"],methode:["méthode","méthodes"],lecon:["leçon","leçons"],correction:["correction","corrections"],chat:["discussion","discussions"],souvenir:["souvenir","souvenirs"]};
  const TIME={0:"Toujours, à chaque ouverture d'Atlas"},call=(path,body)=>api("/api/parc/"+path,body);
  const STATE={sans:"Allumé, mais Atlas n'y est pas ouvert, ou sa version est trop ancienne.",ancien:"Son Atlas n'a pas la même version : mets-le à jour."};
  let data=null,busy=false,asking="",slider=null,lent="",drawn="",links="",chats=null;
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
  /** Un PC relié : présent ou non, activé ou non, et ce qui se partage avec lui. */
  function linked(p,names){
    const c=el("div","pc-row pc-link"),t=el("div"),got=amount(p.recu),given=amount(p.donne),pick=el("select"),field=el("label","field","Apprentissage partagé");
    t.append(el("strong","",p.nom),el("small","",(p.id==="chez"?"Ce PC lui prête sa puissance":"Il prête sa puissance à ce PC")+(p.fin?", "+end(p.fin):"")),
      el("p","hint",!p.present?"Éteint, ou Atlas n'y est pas ouvert. Il se reconnectera tout seul.":p.active?"Connecté.":"Connecté, mais désactivé : il ne travaille pas."));
    if(p.texte)t.append(el("p","hint",p.texte));
    if(got||given)t.append(el("small","",[got&&"Reçu : "+got,given&&"Donné : "+given].filter(Boolean).join(". ")+"."));
    for(const [v,name] of Object.entries(names))if(Number(v)<=p.max)pick.append(new Option(name,v));
    pick.value=p.niveau;pick.title="Ce que ce PC échange avec « "+p.nom+" »";pick.onchange=()=>act("savoir",{id:p.id,niveau:Number(pick.value)})();field.append(pick);
    if(p.autre!=null&&p.autre<p.niveau)field.append(el("small","","L'autre PC a choisi moins : « "+names[p.autre]+" »."));
    const side=el("div","pc-side");side.append(onSwitch(p.active,"Désactivé, ce PC garde sa place et sa liaison, mais ne travaille plus",on=>act("activer",{id:p.id,on})()),
      button("Retirer",()=>{if(confirm("Retirer « "+p.nom+" » ? Pour le relier de nouveau, il faudra une invitation. Pour une pause, utilise plutôt l'interrupteur."))act(p.id==="chez"?"quitter":"retirer",{id:p.id})()},"secondary danger"));
    c.append(t,side,field);return c;
  }
  function drawLinks(d){
    const key=JSON.stringify(d.savoir);if(key===links||document.activeElement?.closest?.(".pc-link")&&document.activeElement.matches("select"))return;links=key;
    for(const id of ["pc-linked","cluster-linked"])$(id).replaceChildren(...(d.savoir.liens.length?d.savoir.liens.map(p=>linked(p,d.savoir.niveaux)):[el("p","hint","Aucun PC relié pour l'instant.")]));
  }
  /** Des discussions sont arrivées d'un autre PC : la liste et la discussion ouverte se mettent à jour. */
  async function newChats(n){
    if(chats===null){chats=n;return}if(n===chats||state.busy||document.querySelector(".message textarea"))return;chats=n;await loadChats();
    if(!(state.chat>0))return;if(!state.chats.some(c=>c.id===state.chat)){if(state.chats.length)await selectChat(state.chats[0].id);else await newChat();return}
    const now=await api("/api/messages?id="+state.chat),mark=l=>JSON.stringify(l.map(m=>[m.id,m.content]));if(!state.busy&&mark(now)!==mark(state.messages))await selectChat(state.chat);
  }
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
    const free=el("label","memory-toggle"),box=el("input");box.type="checkbox";box.checked=j.limits.libre;box.onchange=()=>act("preter",{limits:{libre:box.checked}})();free.append(box," Seulement quand personne ne se sert de ce PC");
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
    slider=powerSlider(50,"Puissance maximum à prêter");$("bell-power").replaceChildren(slider);$("bell-free").checked=false;$("bell-time").value="4";$("bell-share").value="1";sharing();
    if(!dialog.open)dialog.showModal();
  }
  const answer=ok=>async()=>{
    $("bell-text").textContent="";try{incoming((await call("repondre",ok?{ok,hours:Number($("bell-time").value),savoir:Number($("bell-share").value),limits:{puissance:Number(slider.input.value),libre:$("bell-free").checked}}:{ok})).incoming)}catch(e){$("bell-text").textContent=e.message}
  };
  async function poll(){
    if(busy)return;busy=true;
    try{const open=$("pc-dialog").open||$("cluster-dialog").open,d=await call("sonnette"+(open?"?pc=1":""));incoming(d.incoming);if(open){data=d;draw()}await newChats(d.discussions)}catch{}finally{busy=false}
  }
  $("bell-yes").onclick=answer(true);$("bell-no").onclick=answer(false);
  $("bell-dialog").addEventListener("cancel",e=>{e.preventDefault();$("bell-no").click()});
  for(const [id,key] of [["pc-bell","on"],["pc-home","maison"]])$(id).onchange=()=>act("sonnette",{[key]:$(id).checked})();
  for(const id of ["pcs-open","core-pcs","parc-pcs","cluster-pcs"])$(id).onclick=()=>{for(const x of ["core-dialog","parc-dialog","cluster-dialog"])if($(x).open)$(x).close();drawn=lent=links="";say("");$("pc-dialog").showModal();poll()};
  $("bell-time").append(...[1,4,12,24].map(h=>new Option("Pendant "+(h===1?"1 heure":h+" heures"),h)),new Option(TIME[0],0));
  $("bell-share").append(new Option("Tout, avec mes discussions et mes souvenirs",3),new Option("Les fiches, sites lus, leçons et corrections",2),new Option("Seulement les réseaux de neurones et les exercices",1),new Option("Rien",0));
  function sharing(){
    const always=$("bell-time").value==="0",all=always&&$("bell-share").value==="3";$("bell-share-box").classList.toggle("hidden",!always);
    $("bell-private").textContent=(all?"Tes discussions et tes souvenirs iront aussi sur l'autre PC, et les siens ici : garde « Tout » seulement s'il est à toi. Tes fichiers restent ici.":"Tes discussions, tes souvenirs, tes fichiers et tes IA restent sur ce PC.")+" Tu peux changer d'avis à tout moment dans « Mes autres PC ».";
  }
  $("bell-time").onchange=$("bell-share").onchange=sharing;document.addEventListener("pc-list",()=>{links="";poll()});
  poll();setInterval(poll,3000);
})();
