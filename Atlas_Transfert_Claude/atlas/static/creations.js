"use strict";
// Créations d'Atlas (v0.63.0) : voir, éteindre, rallumer ou supprimer ce qu'Atlas a créé. Utilise app.js et agent.js.
(()=>{
  const PAGE=50,day=t=>t?new Date(t*1000).toLocaleDateString("fr-FR",{day:"numeric",month:"long",year:"numeric"}):"";
  let data=null,open="",search="",offset=0,busy=false,more=new Set();
  const say=(text,bad)=>{const out=$("creations-feedback");out.textContent=text;out.classList.toggle("warning-text",!!bad)};
  const post=async(path,body,done)=>{
    if(busy)return;busy=true;say("");
    try{data=await api("/api/creations/"+path,body);if(done)say(done)}catch(e){say(e.message,true)}
    finally{busy=false;await render()}
  };
  function toggle(b){
    const l=el("label","brick-switch"),c=el("input"),t=el("span","",b.allumé?"Allumée":"Éteinte");
    c.type="checkbox";c.checked=b.allumé;c.setAttribute("role","switch");c.setAttribute("aria-label","En service : "+b.nom);l.title=b.allumé?"Atlas s'en sert. Éteins-la pour qu'il l'ignore":"Atlas ne s'en sert plus. Rallume-la quand tu veux";
    c.onchange=()=>{c.disabled=true;post("set",{id:b.id,on:c.checked},"« "+b.nom+" » : "+(c.checked?"rallumée.":"éteinte. Atlas ne s'en sert plus."))};
    l.append(c,t);return l;
  }
  const remove=b=>{const x=button("Supprimer",()=>ask(b),"secondary danger");x.title="La met dans la corbeille, d'où tu peux la reprendre";x.setAttribute("aria-label","Supprimer : "+b.nom);return x};
  function panel(title,lines,label,go){
    const box=$("creations-ask"),back=document.activeElement,h=el("h3","",title),list=el("ul"),bar=el("div","button-row");h.id="creations-ask-title";
    const shut=()=>{box.classList.add("hidden");box.replaceChildren();back?.focus?.()};
    list.append(...lines.map(x=>el("li","",x)));bar.append(button(label,()=>{shut();go()},"primary"),button("Annuler",shut,"secondary"));
    box.onkeydown=e=>{if(e.key==="Escape"){e.preventDefault();e.stopPropagation();shut()}};
    box.replaceChildren(h,list,bar);box.classList.remove("hidden");const body=box.closest(".dialog-body");body.scrollTop+=box.getBoundingClientRect().top-body.getBoundingClientRect().top-40;box.focus({preventScroll:true});
  }
  async function ask(b){
    try{
      const d=await api("/api/creations/besoins?id="+encodeURIComponent(b.id));
      panel("Supprimer « "+b.nom+" » ?",[...d.besoins,"Elle va dans la corbeille, en bas de cette page. Tu peux la reprendre."],"Mettre dans la corbeille",()=>post("delete",{id:b.id},"« "+b.nom+" » est dans la corbeille."));
    }catch(e){say(e.message,true)}
  }
  async function inside(b){
    const box=el("section","panel brick-inside"),find=el("input"),field=el("div","field"),list=el("div","notes-list"),bar=el("div","button-row");
    find.type="search";find.placeholder="Chercher dans ces notes";find.setAttribute("aria-label","Chercher dans ces notes");find.value=search;find.maxLength=100;
    const load=async()=>{
      const d=await api("/api/creations/notes?id="+encodeURIComponent(b.id)+"&q="+encodeURIComponent(search)+"&offset="+offset);
      if(offset&&offset>=d.total){offset=Math.max(0,offset-PAGE);return load()}
      list.replaceChildren(...(d.notes.length?d.notes.map(n=>{const x={id:"notes:#"+n.id,nom:n.nom,allumé:n.allumé};return noteItem(n.nom,day(n.créé),toggle(x),remove(x))}):[el("p","hint","Aucune note trouvée.")]));
      const go=(label,to)=>button(label,()=>{offset=to;load().catch(e=>say(e.message,true))},"secondary");
      bar.replaceChildren(el("span","hint",d.total?(offset+1)+" à "+Math.min(offset+PAGE,d.total)+" sur "+d.total:""));
      if(offset)bar.append(go("Précédentes",offset-PAGE));if(offset+PAGE<d.total)bar.append(go("Suivantes",offset+PAGE));
    };
    let wait;find.oninput=()=>{search=find.value;offset=0;clearTimeout(wait);wait=setTimeout(()=>load().catch(e=>say(e.message,true)),250)};
    box.append(el("h4","","Notes de « "+b.nom+" »"),field,list,bar);field.append(find);await load();return box;
  }
  function brick(b,g){
    const card=el("article","brick"+(b.allumé===false?" off":"")),foot=el("div","brick-foot");card.dataset.kind=g.id;
    const effect=el("p","clamp",b.effet);effect.title=b.effet;
    card.append(el("strong","",b.nom),effect,el("small","",[b.origine,day(b.créé)].filter(Boolean).join(" · ")));
    if(b.détail)card.append(el("small","",b.détail));
    if(b.allumé!==null)foot.append(toggle(b));
    if(b.contenu){const x=button(open===b.id?"Refermer":"Voir les notes",()=>{open=open===b.id?"":b.id;search="";offset=0;render()},"secondary");x.setAttribute("aria-expanded",open===b.id);foot.append(x)}
    if(g.panneau)foot.append(button("Ouvrir « Le programme d'Atlas »",()=>{$("creations-dialog").close();programPanel.show()},"secondary"));
    else foot.append(remove(b));
    card.append(foot);return card;
  }
  async function render(){
    if(!data)return;
    const q=$("creations-find").value.trim().toLowerCase(),show=$("creations-show").value,out=[];
    $("creations-sum").textContent=data.total?plural(data.total,"brique")+" : "+plural(data.allumées,"allumée")+", "+plural(data.éteintes,"éteinte")+".":"Atlas n'a encore rien créé. Ses premières briques arriveront quand tu lui feras apprendre un site, écrire un skill, ou quand tu activeras l'intelligence évolutive.";
    for(const g of data.groupes){
      const rows=g.briques.filter(b=>(!q||[b.nom,b.effet,b.origine,g.nom].join(" ").toLowerCase().includes(q))&&(!show||b.allumé===(show==="on")));
      if(!rows.length&&!g.erreur)continue;
      const box=el("section","brick-group"),grid=el("div","brick-grid"),limit=more.has(g.id)?rows.length:12;box.append(el("h3","",g.nom+" ("+rows.length+")"),el("p","hint",g.aide));
      if(g.erreur)box.append(el("p","hint warning-text","Atlas n'a pas pu lire ces briques : "+g.erreur));
      for(const b of rows.slice(0,limit)){grid.append(brick(b,g));if(open===b.id)try{grid.append(await inside(b))}catch(e){open="";say(e.message,true)}}
      box.append(grid);if(rows.length>limit){const bar=el("div","button-row");bar.append(button("Voir les "+rows.length+" briques",()=>{more.add(g.id);render()},"secondary"));box.append(bar)}
      out.push(box);
    }
    if(!out.length&&data.total)out.push(el("p","hint","Aucune brique ne correspond à ta recherche."));
    const top=$("creations-dialog").querySelector(".dialog-body"),at=top.scrollTop;$("creations-list").replaceChildren(...out);
    const bin=$("creations-bin"),n=data.corbeille.length,head=el("div","panel-heading");head.append(el("h3","","Corbeille"+(n?" ("+n+")":"")));
    if(n)head.append(button("Vider la corbeille",()=>panel("Effacer pour de bon "+plural(n,"brique")+" ?",["Cette action ne peut pas être annulée."],"Effacer pour de bon",()=>post("purge",{all:true},"La corbeille est vide.")),"secondary danger"));
    bin.replaceChildren(head,el("p","hint",n?"Rien ici ne sert plus à Atlas. Reprends une brique, ou efface-la pour de bon.":"Les briques supprimées arrivent ici. Rien n'est effacé sans que tu le demandes."),
      ...data.corbeille.map(r=>noteItem(r.nom,r.genre+" · supprimée le "+day(r.quand),button("Reprendre",()=>post("restore",{n:r.n},"« "+r.nom+" » est de retour."),"secondary"),
        button("Effacer",()=>panel("Effacer « "+r.nom+" » pour de bon ?",["Cette action ne peut pas être annulée."],"Effacer pour de bon",()=>post("purge",{n:r.n},"« "+r.nom+" » est effacée.")),"secondary danger"))));
    if(data.écartées.length)bin.append(el("h4","","Ce qu'Atlas ne refera pas"),el("p","hint","Tu as effacé ou éteint ces créations. Autorise-les si tu veux qu'Atlas puisse les refaire."),
      ...data.écartées.map(r=>noteItem(r.nom,"",button("Autoriser",()=>post("allow",{id:r.id},"Atlas peut refaire « "+r.nom+" »."),"secondary"))));
    top.scrollTop=at;
  }
  $("creations-open").onclick=async()=>{
    $("creations-dialog").showModal();say("");$("creations-ask").classList.add("hidden");$("creations-sum").textContent="Lecture des créations…";open="";more.clear();
    try{data=await api("/api/creations");await render()}catch(e){$("creations-sum").textContent="";say(e.message,true)}
  };
  $("creations-find").oninput=()=>render();$("creations-show").onchange=()=>render();
})();
