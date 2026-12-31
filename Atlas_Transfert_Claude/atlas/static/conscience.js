"use strict";
// Conscience (v0.83.0) : ce qu'Atlas sait de son propre travail, dans « Activité en direct ». Utilise app.js et agent.js ($, el, button, plus, plural, regenerate).
const conscience=(()=>{
  const STATE={travaille:["En cours"," tested"],attend:["En attente"," loaded"],pause:["En pause"," off"],"bloqué":["Bloqué"," off"]};
  const NET={"récolte":"en apprentissage","à l'essai":"à l'essai","prêt":"prêt",actif:"en service","éteint":"éteint"};
  let seen="",busy=false;
  function work(r){
    const box=el("div","note-item"),t=el("div"),[label,tone]=STATE[r.state]||[r.state," off"];
    t.append(el("strong","",r.name+" "),el("span","pill"+tone,label));
    if(r.done!=null&&r.total){const p=el("progress");p.max=r.total;p.value=r.done;p.setAttribute("aria-label","Avancement de "+r.name);t.append(p)}
    const facts=[r.amount,r.left&&"encore environ "+r.left+(r.pace?" à ce rythme":""),r.detail,r.why].filter(Boolean);
    if(facts.length)t.append(el("small","",facts.join(" · ")));
    if(r.guess)t.append(el("small","","Estimation de ses réseaux : "+r.guess+"."));
    box.append(t);return box;
  }
  function draw(d){
    const key=JSON.stringify(d);if(key===seen)return;seen=key;
    $("self-on").checked=d.on;$("self-alerts").checked=d.alerts;$("self-repair").checked=d.repair;$("self-alerts").disabled=$("self-repair").disabled=!d.on;
    $("self-works").replaceChildren(...(d.works.length?d.works.map(work):[el("p","hint","Aucun travail en ce moment.")]));
    $("self-state").textContent=(d.paused?"« Tout arrêter » est actif : rien ne part tout seul. ":"")+(d.on?"":"Journal éteint : Atlas répond encore sur ce qu'il fait, mais ne note plus rien, n'apprend plus, ne prévient plus et ne répare plus.");
    $("self-today").replaceChildren(...(d.today.length?d.today.map(e=>el("p","",e.name+" : "+e.text+".")):[el("p","hint","Rien de noté aujourd'hui.")]));
    $("self-nets").replaceChildren(...d.nets.map(n=>el("p","","Il apprend à "+n.what+" : "+NET[n.state]+" · "+plural(n.examples,"exemple")+(n.needed?", encore "+n.needed+" avant le prochain essai":"")+(n.score[2]?" · juste "+n.score[0]+" fois sur "+n.score[2]+" (sa méthode simple : "+n.score[1]+")":"")+".")),
      ...d.cures.map(c=>el("p","hint","Réparation : "+c.cure+", réussie "+c.wins+" fois sur "+c.tries+".")));
  }
  const act=(path,body)=>plus("conscience/"+path,body).then(draw).catch(dialogError);
  async function refresh(){
    if(busy||document.hidden||!$("activity-dialog").open)return;busy=true;
    try{draw(await plus("conscience"))}catch{}finally{busy=false}
  }
  for(const k of ["on","alerts","repair"])$("self-"+k).onchange=()=>act("config",{[k]:$("self-"+k).checked});
  $("self-forget").onclick=()=>{if(confirm("Effacer le journal des travaux, ce qu'Atlas a appris de ses réparations et ses trois réseaux ? Tes discussions et ta mémoire ne changent pas."))act("oublier",{})};
  $("activity-open").addEventListener("click",()=>{seen="";refresh()});setInterval(refresh,3000);
  // Sous une réponse d'Atlas sur lui-même : ton avis apprend au réseau à reconnaître ces questions.
  function line(msg,question){
    const p=el("p","meta subject-line","Lu dans l'état réel d'Atlas, sans IA. ");if(!msg.id||!question?.id)return p;
    const say=ok=>async()=>{try{await plus("conscience/avis",{chat:state.chat,message:msg.id,ok});if(ok)p.textContent="Noté, merci.";else await regenerate(question)}catch(e){popError(e)}};
    const last=state.messages.indexOf(msg)===state.messages.length-1,yes=button("C'était ma question",say(true),"link-button");yes.title="Atlas apprend à reconnaître ces questions, sur ce PC";p.append(yes);
    if(last){const no=button("Ce n'était pas ma question",say(false),"link-button");no.title="Ton IA répond à la place, et Atlas s'en souvient";p.append(" ",no)}
    return p;
  }
  return {line};
})();
