"use strict";
// Mes autres PC (v0.63.0) : inviter d'un clic, accepter pour un temps ou pour toujours, doser la puissance. Utilise app.js et agent.js ($, el, button, api, noteItem, when).
/** Curseur de 10 à 100 %. ``done(valeur)`` est appelé quand la personne le lâche. */
function powerSlider(value,label,done){
  const box=el("label","power"),head=el("span","power-head"),out=el("output","",value+" %"),i=el("input");
  i.type="range";i.min=10;i.max=100;i.step=5;i.value=value;i.setAttribute("aria-valuetext",value+" %");i.title="Glisse pour choisir la part de cet appareil qu'Atlas peut utiliser au plus";
  const show=()=>{out.textContent=i.value+" %";i.setAttribute("aria-valuetext",i.value+" %");box.style.setProperty("--part",(i.value-10)/90*100+"%")};
  i.oninput=show;if(done)i.onchange=()=>done(Number(i.value));show();head.append(el("span","",label),out);box.append(head,i);box.input=i;return box;
}
(()=>{
  const TIME={0:"Toujours, à chaque ouverture d'Atlas"},call=(path,body)=>api("/api/parc/"+path,body);
  const STATE={sans:"Allumé, mais Atlas n'y est pas ouvert, ou sa version est trop ancienne.",ancien:"Son Atlas n'a pas la même version : mets-le à jour."};
  let data=null,busy=false,asking="",slider=null,lent="",drawn="";
  const say=t=>{$("pc-feedback").textContent=t||""};
  const act=(path,body)=>async()=>{say("");try{await call(path,body)}catch(e){say(e.message)}drawn="";await poll()};
  function end(t){return t?"jusqu'au "+when(t):"à chaque fois qu'Atlas y est ouvert"}
  function row(m){
    const out=data.outgoing,mine=out&&out.ip===m.ip&&["appel","attente","liaison"].includes(out.state),c=el("div","pc-row"),t=el("div");
    const text=!m.online?"Éteint, ou Tailscale y est coupé.":m.device?"Il prête déjà sa puissance à ce PC.":m.helps?"Ce PC lui prête sa puissance.":m.state==="atlas"?"Atlas y est ouvert, prêt à recevoir une invitation.":STATE[m.state]||"Atlas l'interroge…";
    t.append(el("strong","",m.name),el("small","",[m.system,m.via,m.state==="atlas"&&"Atlas "+m.version].filter(Boolean).join(" · ")),el("p","hint",text));c.append(t);
    if(m.state==="atlas"&&!m.device&&!m.helps&&!mine){const b=button("Inviter",act("inviter-pc",{ip:m.ip}),"primary");b.title="Affiche une demande sur ce PC. Rien n'est prêté sans un accord là-bas";b.disabled=!!out&&["appel","attente","liaison"].includes(out.state);c.append(b)}
    if(m.device){const b=button("Retirer",act("retirer",{id:m.device}),"secondary danger");b.title="Ce PC cesse tout de suite d'utiliser sa puissance";c.append(b)}
    return c;
  }
  function going(o){
    if(!o)return[];const wait=["appel","attente"].includes(o.state),box=el("div","pc-going"+(o.state==="relie"?" ok":["refus","echec"].includes(o.state)?" bad":""));
    if(o.state==="attente")box.append(el("p","","Sur « "+o.name+" », vérifie que ce code est le même, puis accepte."),el("strong","pc-code",o.code));
    else box.append(el("p","",o.text||(o.state==="liaison"?"Accepté. Liaison en cours…":"Appel de « "+o.name+" »…")));
    box.append(button(wait?"Annuler":"Fermer",act("annuler-invitation",{}),"secondary"));return[box];
  }
  function draw(){
    const d=data,key=JSON.stringify([d.machines,d.outgoing,d.on,d.home,d.error,d.tailscale]);
    if(key!==drawn){
      drawn=key;const rows=(d.machines||[]).map(row);
      $("pc-machines").replaceChildren(...going(d.outgoing),...(rows.length?rows:[el("p","hint",d.tailscale||d.home?"Aucun autre PC trouvé. Ouvre Atlas sur l'autre PC : il apparaît ici en moins de 30 secondes.":"Allume Tailscale sur les deux PC avec le même compte, ou coche « Aussi sur le réseau de la maison » sur les deux.")]));
      $("pc-bell").checked=d.on;$("pc-home").checked=d.home;$("pc-home").disabled=!d.on;$("pc-error").textContent=d.error;$("pc-error").classList.toggle("hidden",!d.error);
    }
    const j=d.joined,k=JSON.stringify(j);if(k===lent||$("pc-lent").contains(document.activeElement)&&document.activeElement.type==="range")return;lent=k;
    if(!j){$("pc-lent").replaceChildren(el("p","hint","Ce PC ne prête rien en ce moment."));return}
    const free=el("label","memory-toggle"),box=el("input");box.type="checkbox";box.checked=j.limits.libre;box.onchange=()=>act("preter",{limits:{libre:box.checked}})();free.append(box," Seulement quand personne ne se sert de ce PC");
    $("pc-lent").replaceChildren(el("p","","Ce PC prête sa puissance à « "+(j.to||j.host)+" », "+(j.end?end(j.end):"à chaque fois qu'Atlas est ouvert ici")+"."+(j.running?"":" Le prêt est arrêté : rouvre Atlas pour reprendre.")),
      powerSlider(j.limits.puissance||50,"Puissance prêtée au plus",v=>act("preter",{limits:{puissance:v}})()),free,button("Ne plus prêter ce PC",act("quitter",{}),"secondary danger"));
  }
  /** Une demande vient d'arriver : elle s'affiche par-dessus tout le reste. */
  function incoming(i){
    const dialog=$("bell-dialog");
    if(!i){if(dialog.open)dialog.close();asking="";return}
    const waiting=i.state==="attente";$("bell-yes").disabled=$("bell-no").disabled=!waiting;$("bell-text").textContent=waiting?"":"Accepté. Liaison en cours…";
    if(asking===i.code)return;asking=i.code;
    $("bell-who").textContent="« "+i.name+" » demande la puissance de ce PC";$("bell-code").textContent=i.code;
    $("bell-from").textContent=i.mine?"Il est dans ton compte Tailscale.":"Il est sur ton réseau local. Accepte seulement si le même code s'affiche sur son écran.";
    slider=powerSlider(50,"Puissance maximum à prêter");$("bell-power").replaceChildren(slider);$("bell-free").checked=false;$("bell-time").value="4";
    if(!dialog.open)dialog.showModal();
  }
  const answer=ok=>async()=>{
    $("bell-text").textContent="";try{incoming((await call("repondre",ok?{ok,hours:Number($("bell-time").value),limits:{puissance:Number(slider.input.value),libre:$("bell-free").checked}}:{ok})).incoming)}catch(e){$("bell-text").textContent=e.message}
  };
  async function poll(){
    if(busy)return;busy=true;
    try{const open=$("pc-dialog").open,d=await call("sonnette"+(open?"?pc=1":""));incoming(d.incoming);if(open){data=d;draw()}}catch{}finally{busy=false}
  }
  $("bell-yes").onclick=answer(true);$("bell-no").onclick=answer(false);
  $("bell-dialog").addEventListener("cancel",e=>{e.preventDefault();$("bell-no").click()});
  for(const [id,key] of [["pc-bell","on"],["pc-home","maison"]])$(id).onchange=()=>act("sonnette",{[key]:$(id).checked})();
  for(const id of ["pcs-open","core-pcs","parc-pcs"])$(id).onclick=()=>{for(const x of ["core-dialog","parc-dialog"])if($(x).open)$(x).close();drawn=lent="";say("");$("pc-dialog").showModal();poll()};
  $("bell-time").append(...[1,4,12,24].map(h=>new Option("Pendant "+(h===1?"1 heure":h+" heures"),h)),new Option(TIME[0],0));
  poll();setInterval(poll,3000);
})();
