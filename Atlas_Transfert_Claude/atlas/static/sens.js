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
  const load=async()=>show(await api("/api/sens"));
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
  /** Montre ce qui serait relu, puis lance si la personne est d'accord. */
  const again=all=>async()=>{
    const say=t=>$("again-text").textContent=t,n=x=>x.toLocaleString("fr-FR");for(const id of ["again-all","again-cut"])$(id).disabled=true;say("Atlas compte…");
    try{
      const r=await api("/api/reprendre?tout="+(all?1:0)),index=r.index&&r.textes>0;
      if(!r.documents&&!r.fiches&&!index){say(r.index?"Rien à relire : tout est déjà en entier.":"Rien à relire. L'index par le sens n'est pas en service : crée-le d'abord.");return}
      const rows=[r.documents?"• "+n(r.documents)+" document(s) du PC à relire":"",r.fiches?"• "+n(r.fiches)+" fiche(s) de documents à réécrire par ton IA":"",index?"• "+n(r.textes)+" texte(s) à indexer, soit "+n(r.passages)+" passages":""].filter(Boolean);
      if(!confirm((all?"Tout reprendre en entier ?":"Relire ce qui était coupé ?")+"\n\n"+rows.join("\n")+"\n\n"+(all?"Ça peut durer des heures, voire des jours. ":"")+"Tes textes et tes fiches servent jusqu'à leur remplacement. Tu peux mettre en pause et fermer Atlas : il reprendra.")){say("");return}
      if(!await suivi.ready("tout relire")){say("");return}
      const done=await api("/api/reprendre",{tout:all});
      say((done.note||"C'est lancé.")+(done.documents||done.fiches?" Les documents se suivent dans « Agent et accès », « Apprendre ces lieux ».":"")+(done.index?" L'index se suit ici, avec « Pause ».":""));await load();
    }catch(e){say("");dialogError(e)}finally{for(const id of ["again-all","again-cut"])$(id).disabled=false}
  };
  $("again-all").onclick=again(true);$("again-cut").onclick=again(false);
  $("sense-try").onsubmit=e=>{e.preventDefault();test()};
  $("lexicon-form").onsubmit=e=>{e.preventDefault();words()};
  $("lexicon-add").onsubmit=e=>{e.preventDefault();const w=$("lexicon-other").value.trim();if(w)link(w,true)};
  suivi.after.push(()=>{if($("memory-dialog").open)load().catch(()=>{})});
  for(const id of ["memory-open","quick-memory"])$(id).addEventListener("click",()=>{load().catch(()=>{});clearInterval(timer);timer=setInterval(()=>{if(!$("memory-dialog").open){clearInterval(timer);return}load().catch(()=>{})},3000)});
})();
