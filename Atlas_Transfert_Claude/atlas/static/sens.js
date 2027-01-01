"use strict";
// Index du contenu de la mémoire (v0.74.0) : mots, lexique et sens. Utilise app.js.
(()=>{
  let timer=null,word="";const KIND={code:"Code",panne:"Panne",annonce:"Annonce",guide:"Guide",texte:"Texte"};
  function show(r){
    const busy=r.running||r.waiting;
    $("sense-start").textContent=!r.on?"Créer l'index":r.model?"Mettre à jour":"Ajouter la recherche par le sens";
    $("sense-start").classList.toggle("hidden",busy||r.paused||r.on&&!r.left&&!!r.model);
    $("sense-pause").classList.toggle("hidden",!(r.running||r.paused));$("sense-pause").textContent=r.paused?"Reprendre":"Pause";$("sense-pause").dataset.on=r.paused?"1":"";
    $("sense-erase").classList.toggle("hidden",!r.on&&!r.vectors||busy);
    suivi.draw("sense","index",r,"sense-status");
    if(r.on&&!r.model&&!r.waiting)$("sense-status").textContent+=" · La recherche par le sens n'est pas installée : seuls les mots servent.";
  }
  const load=async()=>{show(await api("/api/sens"));await follow()};
  async function start(){
    $("sense-start").disabled=true;
    try{
      if(!await suivi.ready("créer l'index"))return;
      suivi.check("sense","index");
      let r=await api("/api/sens/start",{});
      if(r.need){
        if(confirm("Télécharger « "+r.need+" » ("+r.size+") ?\n\nCe petit modèle relie une question en français à du code ou à une page en anglais. Il reste sur ton PC et travaille sur le processeur.\n\n« Annuler » : Atlas te proposera l'index par les mots, sans téléchargement."))r=await api("/api/sens/start",{download:true});
        else if(!r.on&&confirm("Créer l'index avec les mots seulement, sans rien télécharger ?"))r=await api("/api/sens/start",{mots:true});
      }
      show(r);if(r.state)$("sense-job").scrollIntoView({block:"nearest"});suivi.started("index")}catch(e){dialogError(e)}finally{$("sense-start").disabled=false}
  }
  async function test(){
    const q=$("sense-query").value.trim();if(!q)return;
    $("sense-results").replaceChildren(el("p","hint","Recherche…"));
    try{const r=await api("/api/sens/essai?"+new URLSearchParams({q}));
      const rows=r.resultats.map(x=>{const d=el("div","note-item"),t=el("div"),b=el("div","badges");
        t.append(el("strong","",x.titre),el("small","desc",x.extrait));
        if(x.genre)b.append(el("span","pill",KIND[x.genre]||x.genre));
        if(x.sens!==null){const p=el("span","pill","Sens "+x.sens+" %");p.title="Proximité de sens avec ta question. Sous 20 %, Atlas écarte le texte";b.append(p)}
        if(x.mots.length)b.append(el("span","pill","Mots : "+x.mots.join(", ")));
        t.append(b);d.append(t);return d});
      $("sense-results").replaceChildren(el("p","hint",(rows.length?"Atlas donnerait "+rows.length+" passage(s) à l'IA"+(r.dossier?", du dossier « "+r.dossier+" » d'abord":"")+".":"Rien d'assez proche : Atlas ne joindrait aucun texte.")+(r.sens?"":" Recherche par les mots seulement.")),...rows);
    }catch(e){$("sense-results").replaceChildren();dialogError(e)}
  }
  async function words(){
    word=$("lexicon-word").value.trim();$("lexicon-add").classList.toggle("hidden",!word);
    if(!word){$("lexicon-list").replaceChildren();return}
    try{chips((await api("/api/sens/mot?"+new URLSearchParams({mot:word}))).liens)}catch(e){dialogError(e)}
  }
  function chips(rows){
    $("lexicon-list").replaceChildren(...(rows.length?rows.map(r=>{const b=button(r.mot+" ×",()=>link(r.mot,false));b.className="secondary";b.title=(r.a_toi?"Ajouté par toi. ":"Trouvé dans tes fiches. ")+"Appuie pour séparer ces deux mots";b.setAttribute("aria-label","Séparer « "+word+" » et « "+r.mot+" »");return b}):[el("p","hint","Aucun mot lié pour l'instant.")]));
  }
  async function link(other,on){try{chips((await api("/api/sens/lien",{a:word,b:other,on})).liens);if(on)$("lexicon-other").value=""}catch(e){dialogError(e)}}
  $("sense-start").onclick=start;
  $("sense-pause").onclick=async()=>{try{show(await api("/api/sens/pause",{paused:!$("sense-pause").dataset.on}))}catch(e){dialogError(e)}};
  $("sense-erase").onclick=async()=>{if(!confirm("Effacer l'index ? Tes textes et tes corrections du lexique restent. Il faudra tout relire pour le refaire."))return;try{show(await api("/api/sens/effacer",{}))}catch(e){dialogError(e)}};
  // v0.88.0 : « Tout reprendre en entier ». Un aperçu avec des cases, puis l'avancement étape par étape.
  const num=x=>x.toLocaleString("fr-FR"),say=t=>$("again-text").textContent=t;let plan=null;
  const last=s=>s<60?"moins d'une minute":s<5400?"environ "+Math.round(s/60)+" min":s<172800?"environ "+Math.round(s/3600)+" h":"environ "+Math.round(s/86400)+" jours";
  const WHAT={documents:p=>[p.documents&&num(p.documents)+" document(s) à relire",p.fiches&&num(p.fiches)+" fiche(s) à réécrire"],
    sites:p=>[p.pages&&num(p.pages)+" page(s) à relire sur "+num(p.sites)+" site(s)"],web:p=>[p.pages&&num(p.pages)+" page(s) à relire"],
    index:p=>[p.pret?p.textes&&num(p.textes)+" texte(s), "+num(p.passages)+" passages":"Pas en service : appuie d'abord sur « Créer l'index »"],doublons:p=>[p.textes&&num(p.textes)+" texte(s) à comparer, sans IA"]};
  const work=p=>p.id==="index"?p.pret&&p.textes>0:p.id==="documents"?p.documents+p.fiches>0:p.id==="doublons"?p.textes>1:p.pages>0;
  const ticked=()=>plan.rows.filter(r=>r.box.checked);
  function sum(){
    const on=ticked();$("again-go").disabled=!on.length;
    $("again-sum").textContent=on.length?"Durée estimée : "+last(on.reduce((n,r)=>n+r.p.secondes,0))+" de travail. C'est une estimation : elle dépend de ton IA, de ta connexion et du temps où tu te sers du PC.":"Coche au moins une partie.";
  }
  const again=all=>async()=>{
    for(const id of ["again-all","again-cut"])$(id).disabled=true;say("Atlas compte…");
    try{
      const r=await api("/api/reprendre?tout="+(all?1:0));plan={all,rows:[]};
      $("again-title").textContent=all?"Tout reprendre en entier":"Relire ce qui était coupé";
      $("again-parts").replaceChildren(...r.parties.map(p=>{
        const row=el("label","memory-toggle"),box=el("input"),text=el("span"),can=work(p);box.type="checkbox";box.checked=can&&(all||p.id!=="doublons");box.disabled=!can;box.onchange=sum;box.dataset.part=p.id;
        text.append(el("strong","",p.nom),el("small","desc",(WHAT[p.id](p).filter(Boolean).join(", ")||"Rien à refaire")+(can?" · "+last(p.secondes):"")));
        row.append(box," ",text);plan.rows.push({p,box});return row}));
      $("again-plan").classList.remove("hidden");say("");sum();$("again-plan").scrollIntoView({block:"nearest"});
    }catch(e){say("");dialogError(e)}finally{for(const id of ["again-all","again-cut"])$(id).disabled=false}
  };
  const SAID={en_cours:"Reprise en cours",pause:"Reprise en pause",terminee:"Reprise terminée",arretee:"Reprise arrêtée"},MARK={fait:"✓",en_cours:"▶",a_faire:"○"};
  function drawAgain(r){
    const active=r.etat==="en_cours"||r.etat==="pause",hide=(id,x)=>$(id).classList.toggle("hidden",x);
    hide("again-job",!r.etat);if(active)hide("again-plan",true);
    for(const id of ["again-all","again-cut"])hide(id,active);
    if(!r.etat)return;
    $("again-state").textContent=SAID[r.etat]+(r.fin?" le "+new Date(r.fin*1000).toLocaleString("fr-FR",{dateStyle:"short",timeStyle:"short"}):"");
    $("again-steps").replaceChildren(...r.etapes.map(x=>{const li=el("li","",(MARK[x.etat]?MARK[x.etat]+" ":"")+x.nom+(x.etat==="en_cours"&&x.total?" : encore "+num(x.reste)+" sur "+num(x.total):""));
      if(x.etat==="en_cours"&&x.total){const bar=el("progress");bar.max=x.total;bar.value=Math.max(0,x.total-x.reste);bar.setAttribute("aria-label","Avancement : "+x.nom);li.append(bar)}return li}));
    $("again-now").textContent=[r.message,...r.notes,r.eteints?num(r.eteints)+" doublon(s) mis de côté. Rien n'est supprimé.":r.annule?"Tri annulé : tous les textes servent de nouveau.":""].filter(Boolean).join(" ");
    hide("again-pause",!active);hide("again-stop",!active);$("again-pause").textContent=r.etat==="pause"?"Reprendre":"Pause";$("again-pause").dataset.on=r.etat==="pause"?"1":"";
    hide("again-undo",!r.eteints);hide("again-left",active);
    if(active)$("again-list").replaceChildren();
  }
  const follow=async()=>drawAgain(await api("/api/reprendre/etat"));
  const order=(id,path,ask)=>$(id).onclick=async()=>{if(ask&&!confirm(ask))return;$(id).disabled=true;try{drawAgain(await api("/api/reprendre/"+path(),{}))}catch(e){dialogError(e)}finally{$(id).disabled=false}};
  $("again-all").onclick=again(true);$("again-cut").onclick=again(false);
  $("again-cancel").onclick=()=>$("again-plan").classList.add("hidden");
  $("again-go").onclick=async()=>{
    const parts=ticked().map(r=>r.p.id);$("again-go").disabled=true;
    try{if(parts.some(x=>x!=="doublons")&&!await suivi.ready("tout reprendre"))return;
      drawAgain(await api("/api/reprendre",{tout:plan.all,parties:parts}));$("again-job").scrollIntoView({block:"nearest"})}catch(e){dialogError(e)}finally{$("again-go").disabled=false}};
  order("again-pause",()=>$("again-pause").dataset.on?"suite":"pause");
  order("again-stop",()=>"stop","Arrêter la reprise ? Ce qui est déjà relu reste. Le reste garde sa version d'avant.");
  order("again-undo",()=>"rallumer");
  $("again-left").onclick=async()=>{try{const r=await api("/api/reprendre/restes");
    $("again-list").replaceChildren(el("p","hint",r.total?num(r.total)+" texte(s) gardent leur ancienne version"+(r.total>r.liste.length?", les "+r.liste.length+" premiers sont ici":"")+" :":"Tout a pu être relu."),...r.liste.map(x=>{const d=el("div","note-item"),t=el("div");t.append(el("strong","",x.titre),el("small","desc",x.motif+(x.lieu?" · "+x.lieu:"")));d.append(t);return d}))}catch(e){dialogError(e)}};
  $("sense-try").onsubmit=e=>{e.preventDefault();test()};
  $("lexicon-form").onsubmit=e=>{e.preventDefault();words()};
  $("lexicon-add").onsubmit=e=>{e.preventDefault();const w=$("lexicon-other").value.trim();if(w)link(w,true)};
  suivi.after.push(()=>{if($("memory-dialog").open)load().catch(()=>{})});
  for(const id of ["memory-open","quick-memory"])$(id).addEventListener("click",()=>{load().catch(()=>{});clearInterval(timer);timer=setInterval(()=>{if(!$("memory-dialog").open){clearInterval(timer);return}load().catch(()=>{})},3000)});
})();
