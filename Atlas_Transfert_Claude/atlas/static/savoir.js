// v0.50.0 : « Savoir technique ». Fiches de dépannage livrées avec Atlas, bibliothèques à télécharger et sites à connaître.
const savoir=(()=>{
  let data=null,timer=0,shown="";
  const link=(url,text)=>{const u=safeURL(url);if(!u)return el("span","",text);const a=el("a","",text);a.href=u;a.target="_blank";a.rel="noopener noreferrer";return a};
  const danger=text=>{const p=el("p","savoir-danger");p.append(el("strong","","Danger : "),document.createTextNode(text));return p};
  const row=(id,title,url,kind)=>{const a=link(url,"");a.className="source";a.append(el("span","",id),el("span","",title),el("small","",kind+" ↗"));return a};

  // ----- avec une réponse du chat : les dangers avant le texte, car une petite IA les oublie souvent -----
  const warn=k=>[...new Set((k.fiches||[]).map(s=>s.danger).filter(Boolean))].map(danger);
  function box(k){
    const out=el("div","sources savoir-used"),sheets=k.fiches||[],pages=k.pages||[];
    if(!sheets.length&&!pages.length)return el("span");
    out.append(el("div","sources-title","Savoir technique consulté sur ce PC"));
    for(const s of sheets){
      const line=el("div","savoir-line"),open=button(s.titre,()=>launch(s.id),"quiet");open.title="Ouvrir la fiche";line.append(open);
      for(const x of s.sources)line.append(link(x.lien,x.nom+" ↗"));
      out.append(line);
    }
    pages.forEach((p,i)=>out.append(row("B"+(i+1),p.titre,p.lien,p.nom+(p.langue==="français"?"":", en "+p.langue))));
    return out;
  }

  // ----- fiches -----
  function sheet(s,open=false){
    const d=el("details","savoir-sheet");d.dataset.id=s.id;d.open=open;d.append(el("summary","",s.titre));
    if(s.danger)d.append(danger(s.danger));
    const list=el("ul");for(const line of s.texte.split("\n"))list.append(el("li","",line));d.append(list);
    if(s.sources.length){const p=el("p","hint","Sources : ");s.sources.forEach((x,i)=>{if(i)p.append(" · ");p.append(link(x.lien,x.nom))});d.append(p)}
    const ask=iconButton("message","En parler à Atlas",()=>{$("savoir-dialog").close();$("prompt").value=s.titre+" : ";$("prompt").focus()},"secondary");ask.title="Prépare une question sur cette panne dans le chat";
    d.append(ask);return d;
  }
  function chapters(){
    const target=$("savoir-chapters");target.replaceChildren();
    for(const c of data.chapitres){
      const d=el("details","savoir-chapter");d.append(el("summary","",c.titre));d.lastChild.append(el("small","",siteCount(c.fiches.length,"fiche","fiches")));
      d.append(...c.fiches.map(id=>sheet(data.fiches[id])));target.append(d);
    }
  }
  function show(id){
    for(const d of $("savoir-chapters").querySelectorAll(".savoir-sheet"))if(d.dataset.id===id){d.open=true;d.parentElement.open=true;d.scrollIntoView({block:"start"})}
  }
  async function search(){
    const text=$("savoir-text").value.trim(),target=$("savoir-results"),go=$("savoir-go");if(!text){target.replaceChildren();return}
    go.disabled=true;$("savoir-state").textContent="Recherche…";
    try{
      const r=await api("/api/plus/savoir/chercher",{text});target.replaceChildren(...r.fiches.map((id,i)=>sheet(data.fiches[id],i===0)));
      if(r.pages.length)target.append(el("h4","","Dans tes bibliothèques"));
      r.pages.forEach((p,i)=>{
        const d=el("details","savoir-sheet");d.append(el("summary","",p.titre),el("p","savoir-page",p.texte));
        const from=el("p","hint",p.nom+" ("+p.licence+") · ");from.append(link(p.lien,"Page d'origine ↗"));d.append(from);target.append(d);
      });
      $("savoir-state").textContent=[r.fiches.length||r.pages.length?siteCount(r.fiches.length,"fiche","fiches")+(r.mots?" et "+siteCount(r.pages.length,"page","pages"):""):"Rien trouvé. Essaie avec l'appareil et la panne, par exemple « PS4 ne s'allume pas »"+(r.mots?".":", ou télécharge une bibliothèque plus bas."),...r.notes].join(" ");
    }catch(e){$("savoir-state").textContent="";dialogError(e)}
    go.disabled=false;
  }

  // ----- bibliothèques -----
  const act=(path,body={})=>async()=>{try{render(await api("/api/plus/savoir/"+path,body))}catch(e){dialogError(e)}};
  const size=go=>go<1?Math.round(go*1000)+" Mo":String(go).replace(".",",")+" Go";
  function library(b){
    const box=el("article","savoir-library"),head=el("div","site-head"),busy=data.job.active&&data.job.id===b.id,buttons=el("div","button-row");
    head.append(el("strong","",b.nom),el("span","pill"+(b.installee?"":" off"),busy?"En cours":b.installee?"Prête":b.commencee?"En pause":size(b.go)));
    box.append(head,el("p","",b.resume),el("p","hint",[siteCount(b.pages,"page","pages"),"en "+b.langue,b.date?"version "+b.date.split("-").reverse().join("/"):"",b.licence].filter(Boolean).join(" · ")));
    if(busy){const bar=el("progress");bar.max=100;bar.value=data.job.percent;bar.setAttribute("aria-label","Téléchargement");const stop=button("Mettre en pause",act("pause"),"secondary");stop.title="Ce qui est téléchargé est gardé";buttons.append(stop);box.append(bar)}
    else{
      const get=button(b.installee?"Mettre à jour":b.commencee?"Reprendre":"Télécharger",act("installer",{id:b.id}),b.conseil&&!b.installee?"primary":"secondary");get.disabled=data.job.active;
      get.title=b.installee?"Cherche une version plus récente chez Kiwix":"Télécharge "+size(b.go)+" chez Kiwix, puis contrôle le fichier";buttons.append(get);
      if(b.installee||b.commencee){const del=iconButton("trash","Supprimer",()=>{if(confirm("Supprimer « "+b.nom+" » de ce PC ? Tu pourras la télécharger de nouveau."))act("supprimer",{id:b.id})()},"secondary");del.title="Libère la place sur le disque";buttons.append(del)}
    }
    box.append(buttons);return box;
  }
  function render(d){
    data=d;clearTimeout(timer);
    $("savoir-chat").checked=d.chat;
    $("savoir-free").textContent="Place libre sur le disque : "+size(d.libre)+". Un seul téléchargement à la fois, tu peux fermer cette fenêtre pendant ce temps.";
    $("savoir-job").textContent=d.job.text||"";$("savoir-job").classList.toggle("hidden",!d.job.text);$("savoir-job").classList.toggle("warning",!!d.job.error);
    const first=b=>b.installee||b.commencee||b.conseil||d.job.id===b.id;
    $("savoir-libraries").replaceChildren(...d.bibliotheques.filter(first).map(library));$("savoir-more").replaceChildren(...d.bibliotheques.filter(b=>!first(b)).map(library));
    if(d.job.active&&$("savoir-dialog").open)timer=setTimeout(refresh,1500);
  }
  function sites(){
    $("savoir-sites").replaceChildren(...data.sites.map(s=>{
      const box=el("div","savoir-site"),text=el("div"),learn=button("Apprendre",()=>{$("savoir-dialog").close();openSite(s.lien)},"secondary");
      learn.title="Ouvre « Apprendre un site » avec cette adresse. Rien ne commence sans toi";
      text.append(link(s.lien,s.nom+" ↗"),el("small","",s.langue+" · "+s.resume));box.append(text,learn);return box}));
  }
  const refresh=()=>api("/api/plus/savoir").then(render).catch(()=>{});
  async function launch(id=""){
    try{
      const d=await api("/api/plus/savoir");if(!$("savoir-dialog").open)$("savoir-dialog").showModal();
      render(d);if(!shown){chapters();sites();shown="1";$("savoir-count").textContent=siteCount(Object.keys(d.fiches).length,"fiche","fiches")}
      if(typeof id==="string"&&id)show(id);
    }catch(e){dialogError(e)}
  }
  $("savoir-open").onclick=()=>launch();$("savoir-form").onsubmit=e=>{e.preventDefault();search()};
  $("savoir-chat").onchange=()=>act("reglage",{chat:$("savoir-chat").checked})();$("savoir-dialog").addEventListener("close",()=>clearTimeout(timer));
  return {box,launch,warn};
})();
