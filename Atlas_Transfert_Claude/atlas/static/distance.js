"use strict";
// Travaux confiés à un autre PC relié (v0.77.0). Utilise app.js et agent.js ($, el, button, api, noteItem, when, plural).
const distance=(()=>{
  const WORD={attente:"En attente de l'autre PC",prevoit:"Prépare son plan",en_cours:"Travaille",accord:"T'attend",termine:"Terminé",echec:"Échec",arrete:"Arrêté",refuse:"Refusé",interrompu:"Interrompu"};
  const PILL={termine:"tested",echec:"warn",prevoit:"loaded",en_cours:"loaded"},END=["termine","echec","arrete","refuse"],drafts={},opened=new Set();
  let data={liens:[],travaux:[]},seen="",busy=false;
  const say=t=>{$("agent-far-text").textContent=$("pc-work-text").textContent=t||""};
  const act=(path,body)=>async()=>{say("");try{take(await api("/api/parc/"+path,typeof body==="function"?body():body),true)}catch(e){say(e.message)}};
  /** Le PC choisi dans « Confier un travail », ou rien pour celui-ci. */
  const where=()=>$("agent-where").value,far=()=>data.liens.find(x=>x.id===where())||null;let shown="";
  function choose(){
    const p=far(),t=$("agent-where-text"),key=p?p.id+p.logiciels:"";
    if(key!==shown){shown=key;agentPanel.rights().catch(()=>{})}
    t.textContent=!p?"":(p.present?"":"Ce PC est éteint, ou Atlas n'y est pas ouvert : le travail attendra. ")+(p.lieux.length?"Lieux ouverts là-bas : "+p.lieux.join(", ")+".":"Aucun disque n'y est ouvert à Atlas.")+(p.logiciels?"":" Aucun logiciel n'y est permis.")+" Commandes, Google et connecteurs ne servent pas à distance.";
    for(const id of ["agent-plan","agent-blank"])$(id).parentElement.classList.toggle("hidden",!!p);
    $("agent-helper").closest("label").classList.toggle("hidden",!!p);
    document.querySelector("[data-pick=agent-folder]").classList.toggle("hidden",!!p);
    $("agent-places").replaceChildren(...(p?p.lieux.map(x=>new Option(x)):[]));
  }
  function row(j){
    const d=el("details","agent-run"),s=el("summary"),pill=el("span","pill "+(PILL[j.etat]||"off"),j.arret&&!END.includes(j.etat)?"Arrêt demandé":WORD[j.etat]||j.etat);
    s.append(pill,document.createTextNode(" "+j.but.slice(0,120)),el("small",""," · "+j.pc+" · "+when(j.quand)));d.append(s);
    d.open=opened.has(j.id)||!!j.attend;d.addEventListener("toggle",()=>{d.open?opened.add(j.id):opened.delete(j.id)});
    if(j.attend&&!j.repondu){
      const p=j.attend,card=el("div","approval-card"),bar=el("div","approval-actions"),ta=el("textarea");ta.rows=2;ta.value=drafts[p.id]||"";ta.oninput=()=>{drafts[p.id]=ta.value};
      const send=ok=>act("travail-repondre",()=>({id:j.id,pending:p.id,ok,text:ta.value}));card.append(el("strong","",p.texte));if(p.detail)card.append(el("pre","",p.detail));
      if(p.genre==="question"){ta.setAttribute("aria-label","Ta réponse");card.append(ta);bar.append(button("Fais au mieux",send(false),"secondary"),button("Répondre",send(true),"primary"))}
      else bar.append(button("Refuser",send(false),"secondary"),button("Autoriser cette fois",send(true),"primary"));
      card.append(bar);d.append(card);
    }else if(j.repondu)d.append(el("p","hint","Ta réponse part vers « "+j.pc+" »."));
    if(j.resume)d.append(el("p","agent-summary",j.resume));if(j.erreur)d.append(el("p","hint",j.erreur));
    if(j.etapes.length){const ul=el("ul","hint");ul.append(...j.etapes.map(e=>el("li","",({faite:"✓",lancee:"…",refusee:"✗",erreur:"⚠"}[e.etat]||"•")+" "+e.outil.replaceAll("_"," ")+(e.cible?" : "+e.cible:""))));d.append(ul)}
    const bar=el("div","button-row"),end=END.includes(j.etat);
    if(!end&&!j.arret){const b=button("Arrêter",act("travail-arreter",{id:j.id}),"secondary danger");b.title="Arrête ce travail sur l'autre PC";bar.append(b)}
    if(end||j.arret){const b=button("Effacer",act("travail-effacer",{id:j.id}),"secondary");b.title="Retire ce travail de cette liste. Les fichiers de l'autre PC ne bougent pas";bar.append(b)}
    d.append(bar);return d;
  }
  function link(p){
    const c=el("div","pc-row"),t=el("div");
    t.append(el("strong","",p.nom),el("p","hint",p.texte||(p.fin?"Prêt limité dans le temps : aucun travail ne se confie.":p.permis?"Tu peux aussi lui confier un travail, dans « Confier un travail ».":"Pour lui confier un travail d'ici, fais ce même réglage sur « "+p.nom+" ».")));
    c.append(t);
    if(!p.fin)c.append(onSwitch(p.ici,"« "+p.nom+" » peut confier du travail à l'Atlas de ce PC et répondre à ses demandes d'accord",on=>{
      if(on&&!confirm("Laisser « "+p.nom+" » confier du travail à ce PC ?\n\nL'Atlas de ce PC travaillera avec les logiciels et les lieux que tu as ouverts ici. Depuis « "+p.nom+" », on pourra aussi répondre à ses demandes d'accord. À permettre seulement entre tes propres PC.")){take(data,true);return}
      act("travail-permis",{id:p.id,on})()}));
    return c;
  }
  function take(d,force){
    data=d;const key=JSON.stringify(d);if(!force&&key===seen)return;seen=key;
    const s=$("agent-where"),keep=s.value,open=d.liens.filter(p=>p.permis);s.replaceChildren(new Option("Ce PC",""),...open.map(p=>new Option(p.nom+(p.present?"":" (éteint)"),p.id)));
    s.value=open.some(p=>p.id===keep)?keep:"";$("agent-where-box").classList.toggle("hidden",!open.length);choose();
    $("agent-far-panel").classList.toggle("hidden",!d.travaux.length);if(!$("agent-far").contains(document.activeElement)||document.activeElement.tagName!=="TEXTAREA"||force)$("agent-far").replaceChildren(...d.travaux.map(row));
    $("pc-work").replaceChildren(...(d.liens.length?d.liens.map(link):[el("p","hint","Aucun PC relié pour l'instant.")]));
  }
  async function poll(){if(busy||!$("agent-dialog").open&&!$("pc-dialog").open)return;busy=true;try{take(await api("/api/parc/travaux"))}catch{}finally{busy=false}}
  $("agent-where").onchange=choose;
  for(const id of ["agent-open","pcs-open"])$(id).addEventListener("click",()=>{say("");setTimeout(poll,50)});
  setInterval(poll,2000);
  return {where,far,send:async()=>{take(await api("/api/parc/travail",{id:where(),goal:$("agent-goal").value,folder:$("agent-folder").value,rights:chosen("agent-rights")}),true);$("agent-far-panel").scrollIntoView({behavior:"smooth"});return true}};
})();
