// Petit programme des pages d'Atlas (v0.45.0) : menu entre les pages, mode clair ou sombre, formulaire par e-mail.
(()=>{
  const root=document.documentElement,pages=[...document.querySelectorAll("main[data-page]")],title=document.title;
  const show=(first)=>{
    let id="";try{id=decodeURIComponent(location.hash.slice(1))}catch{}
    const target=id&&document.getElementById(id),page=pages.find(p=>p===target||target&&p.contains(target))||(first||!id?pages[0]:null);
    if(!page)return;
    const same=page.classList.contains("ici");
    for(const p of pages)p.classList.toggle("ici",p===page);
    for(const a of document.querySelectorAll("header nav a"))a.getAttribute("href")==="#"+page.id?a.setAttribute("aria-current","page"):a.removeAttribute("aria-current");
    document.title=page===pages[0]?title:page.dataset.page+" · "+title;
    if(!first||id){if(target&&target!==page)target.scrollIntoView();else if(!same||!first)scrollTo(0,0)}
  };
  if(pages.length>1){addEventListener("hashchange",()=>show(false));show(true)}
  for(const b of document.querySelectorAll(".mode"))b.addEventListener("click",()=>{
    const dark=root.dataset.mode==="sombre"||root.dataset.mode!=="clair"&&matchMedia("(prefers-color-scheme:dark)").matches;
    root.dataset.mode=dark?"clair":"sombre";
  });
  for(const f of document.querySelectorAll("form[data-mail],form:not([action])"))f.addEventListener("submit",e=>{
    e.preventDefault();
    const say=f.querySelector(".etat")||f.appendChild(Object.assign(document.createElement("p"),{className:"etat"})),to=(f.dataset.mail||"").trim();say.setAttribute("role","status");
    if(!/^[^\s@]+@[^\s@]+$/.test(to)){say.textContent="Ce formulaire n'est pas encore relié à une adresse e-mail.";return}
    const lines=[...new FormData(f)].filter(([,v])=>typeof v==="string"&&v.trim()).map(([k,v])=>k+" : "+v);
    location.href="mailto:"+to+"?subject="+encodeURIComponent("Message depuis "+title)+"&body="+encodeURIComponent(lines.join("\n"));
    say.textContent="Votre logiciel de messagerie s'ouvre avec le message prêt à envoyer. Sinon, écrivez à "+to+".";
  });
})();
