"use strict";
// IA de mes autres PC (v0.70.0) : les voir, les copier ici, et permettre à un PC relié de copier celles de ce PC. Utilise app.js et voisins.js ($, el, button, api, goText, onSwitch).
(()=>{
  let drawn="",busy=false;
  const say=t=>{$("copies-text").textContent=t||""};
  const act=(path,body)=>async()=>{say("");try{const d=await api("/api/parc/"+path,body);drawn="";draw(d);if(d.refus?.length)say(d.refus.join(" "))}catch(e){say(e.message)}};
  function job(c,paused){
    const row=el("div","note-item installed-row"),t=el("div"),bar=el("progress");bar.max=100;bar.value=c.fait;bar.setAttribute("aria-label","Copie de "+c.nom);
    t.append(el("strong","",c.nom),el("small","",c.etat==="echec"?"Copie arrêtée. "+c.texte:Math.floor(c.fait)+" % de "+goText(c.go)+", depuis « "+c.de+" ». "+(paused?"Tout est arrêté : appuie sur « Reprendre ».":c.texte)));
    if(c.etat!=="echec")t.append(bar);
    const stop=button(c.etat==="echec"?"Effacer":"Annuler",act("ia-annuler",{nom:c.nom}),"secondary");stop.title="Efface ce qui a déjà été copié";row.append(t,stop);return row;
  }
  function pc(p,d){
    const box=el("div","copies-pc"),head=el("div","panel-heading"),going=new Set(d.copies.filter(c=>c.etat==="copie").map(c=>c.nom)),left=p.ia.filter(m=>!m.ici&&!going.has(m.nom));
    head.append(el("h4","",p.nom));if(left.length>1){const all=button("Tout récupérer",act("ia-prendre",{id:p.id,tout:true}),"primary");all.title="Copie les IA qui manquent ici, la plus légère d'abord, tant qu'il y a de la place";head.append(all)}box.append(head);
    if(p.texte)box.append(el("p","hint",p.texte));
    else if(!p.present)box.append(el("p","hint","Éteint, ou Atlas n'y est pas ouvert."));
    else if(p.fin)box.append(el("p","hint","Prêt limité dans le temps : les IA ne se copient pas."));
    else if(!p.autre)box.append(el("p","hint","Sur « "+p.nom+" », ouvre « Mes IA installées » et active « Laisser copier les IA de ce PC » pour voir ses IA ici."));
    else if(!p.ia.length)box.append(el("p","hint","Aucune IA à copier sur ce PC."));
    const list=el("div","notes-list");
    for(const m of p.ia){
      const row=el("div","note-item installed-row"),t=el("div");t.append(el("strong","",m.nom),el("small","",goText(m.go)+(m.ici?" · Déjà sur ce PC":m.avis?" · "+m.avis[1]:"")));row.append(t);
      if(!m.ici&&!going.has(m.nom)){const b=button("Récupérer",act("ia-prendre",{id:p.id,nom:m.nom}),"secondary");b.title="Copie cette IA depuis « "+p.nom+" »";row.append(b)}
      list.append(row);
    }
    box.append(list);
    if(!p.fin){const l=el("div","copies-allow");l.append(el("span","","Laisser copier les IA de ce PC vers « "+p.nom+" »"),onSwitch(p.partage,"Permet à « "+p.nom+" » de copier les IA installées ici",on=>act("ia-partage",{id:p.id,on})()));box.append(l)}
    return box;
  }
  function draw(d){
    const key=JSON.stringify(d);if(key===drawn)return;drawn=key;
    $("copies-jobs").replaceChildren(...d.copies.map(c=>job(c,d.pause)));
    $("copies-list").replaceChildren(...(d.liens.length?d.liens.map(p=>pc(p,d)):[el("p","hint","Aucun PC relié. Relie d'abord ton autre PC."),button("Mes autres PC",()=>{$("installed-dialog").close();$("pcs-open").click()},"secondary")]));
  }
  async function poll(){if(busy||!$("installed-dialog").open)return;busy=true;try{const n=$("copies-jobs").childElementCount;draw(await api("/api/parc/copies"));if($("copies-jobs").childElementCount<n)reloadInstalled()}catch{}finally{busy=false}}
  $("installed-open").addEventListener("click",()=>{say("");drawn="";setTimeout(poll,50)});setInterval(poll,2000);
})();
