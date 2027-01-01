"use strict";
// Accès au PC (v0.76.0) : accès total, disques, protections, apprentissage, rangement et journal. Utilise app.js et agent.js.
const accesPc=(()=>{
  let data=null,timer=null,seen="",picked=null,planId="";const n=x=>x.toLocaleString("fr-FR"),go=x=>n(Math.round(x/1024**3))+" Go";
  const post=(path,body)=>attempt("acces-feedback",async()=>{const r=await plus("acces/"+path,body);data=r;draw(true);return r});
  const act=(path,body)=>()=>post(path,typeof body==="function"?body():body);
  function place(p){
    const row=el("div","note-item"),t=el("div"),l=el("label","memory-toggle"),c=el("input");
    t.append(el("strong","",p.path),el("small","",p.there?"Atlas peut y travailler":"Introuvable pour l'instant : disque débranché ou NAS éteint"));
    c.type="checkbox";c.checked=p.learn;c.title="Atlas lit les documents de ce lieu et les garde dans sa mémoire";c.onchange=()=>post("learn",{path:p.path,on:c.checked});l.append(c,el("span","","Apprendre"));
    const forget=button("Oublier",async()=>{const r=await post("oublier",{path:p.path});if(!r)return;if(!r.count)return void($("acces-feedback").textContent="Atlas n'a rien appris ici.");
      if(confirm("Retirer de la mémoire "+plural(r.count,"document appris","documents appris")+" ici ? Tes fichiers ne bougent pas."))await post("oublier",{path:p.path,confirm:true})},"secondary");
    forget.title="Retire de la mémoire ce qui vient d'ici. Tes fichiers ne bougent pas";
    const shut=button("Fermer",act("remove",{path:p.path}),"secondary danger");shut.title="Atlas n'a plus accès à ce lieu, tout de suite";
    row.append(t,l,forget,shut);return row;
  }
  function guard(p){
    const l=el("label","memory-toggle"),c=el("input"),t=el("span","",p.label);c.type="checkbox";c.checked=p.on;t.append(el("small","",p.why));l.append(c,t);
    c.onchange=()=>{if(!c.checked&&!confirm("Couper cette protection pour tous les travaux ?\n\n"+p.why+"\n\nPour un seul travail, coupe-la plutôt dans « Confier un travail » : elle se remet ensuite toute seule.")){c.checked=true;return}post("protection",{id:p.id,on:c.checked})};
    return l;
  }
  function learner(l){
    const busy=["travail","attente","pause","bloque"].includes(l.state),pill=$("apprendre-state");
    pill.textContent={arrete:"Arrêté",pause:"En pause",bloque:"Bloqué",travail:"En cours",attente:"En attente",termine:"À jour"}[l.state];pill.className="pill"+(l.state==="travail"?" loaded":l.state==="termine"?" tested":" off");
    $("apprendre-start").classList.toggle("hidden",busy);$("apprendre-pause").classList.toggle("hidden",!busy);$("apprendre-stop").classList.toggle("hidden",!busy);
    $("apprendre-pause").textContent=l.state==="pause"?"Reprendre":"Pause";$("apprendre-pause").dataset.on=l.state==="pause"?"1":"";
    const bar=$("apprendre-bar"),sheet=!l.left&&l.sheets_left;bar.classList.toggle("hidden",!busy||!l.total);bar.max=sheet?l.sheets+l.sheets_left:l.total||1;bar.value=sheet?l.sheets:l.done;
    $("apprendre-text").textContent=[l.text+(l.current&&l.state==="travail"?" : "+l.current:""),l.total?plural(l.learned,"document appris","documents appris")+", "+n(l.skipped)+" laissé(s) de côté, "+n(l.left)+" à lire. "+plural(l.sheets,"fiche écrite","fiches écrites")+(l.sheets_left?", "+n(l.sheets_left)+" à écrire":"")+(l.eta?" (environ "+Math.max(1,Math.round(l.eta/60))+" min)":"")+".":""].filter(Boolean).join(" · ");
    for(const [id,k] of [["apprendre-code","code"],["apprendre-images","images"],["apprendre-fiches","fiches"],["apprendre-pcs","pcs"]])$(id).checked=l.config[k];
    if(document.activeElement!==$("apprendre-max"))$("apprendre-max").value=l.config.max;
    const box=$("apprendre-left");box.classList.toggle("hidden",!l.files.length);box.querySelector("summary").textContent="Fichiers laissés de côté ("+n(l.skipped)+")";
    if(!box.open)box.querySelector("ul").replaceChildren(...l.why.map(w=>el("li","",w.motif+" : "+n(w.count))),...l.files.map(f=>el("li","",f.path+" · "+f.motif)));
  }
  function sorter(s){
    const p=s.plan,box=$("ranger-plan");$("ranger-go").disabled=s.running;$("ranger-stop").classList.toggle("hidden",!s.running);
    $("ranger-text").textContent=s.running?s.message+"…":s.error||(p?{propose:plural(p.rows.length,"fichier à ranger","fichiers à ranger")+" dans "+p.folder+". Rien n'a bougé. "+p.result,vide:"Tout est déjà rangé dans "+p.folder+".",arrete:"Arrêté.",fait:p.result,annule:p.result,echec:"Le rangement n'a pas pu se faire."}[p.state]||"":"");
    const key=p?p.id+p.state+p.undo:"";if(key===planId)return;planId=key;box.replaceChildren();if(!p||s.running){planId="";return}
    const bar=el("div","button-row");
    if(p.state==="propose"){
      picked=new Set(p.rows.keys());const go=button("",()=>post("ranger/appliquer",{id:p.id,rows:[...picked]}),"primary"),say=()=>{go.textContent="Ranger "+plural(picked.size,"fichier");go.disabled=!picked.size};say();
      const groups=new Map();p.rows.forEach((r,i)=>{const f=r.to.split("/").slice(0,-1).join("/");groups.set(f,[...(groups.get(f)||[]),[r,i]])});
      for(const [folder,rows] of [...groups].sort((a,b)=>a[0].localeCompare(b[0],"fr",{numeric:true}))){
        const d=el("details"),sum=el("summary"),all=el("input"),ul=el("div");all.type="checkbox";all.checked=true;all.setAttribute("aria-label","Tout le dossier "+folder);sum.append(all,document.createTextNode(" "+folder+" ("+rows.length+")"));
        const lines=rows.map(([r,i])=>{const l=el("label","memory-toggle"),c=el("input");c.type="checkbox";c.checked=true;c.onchange=()=>{c.checked?picked.add(i):picked.delete(i);say()};const t=el("span","",r.from);if(r.why)t.append(el("small","",r.why));l.append(c,t);ul.append(l);return c});
        all.onclick=e=>e.stopPropagation();all.onchange=()=>{for(const c of lines){c.checked=all.checked;c.onchange()}};d.append(sum,ul);box.append(d);
      }
      bar.append(go);
    }
    if(p.undo){const b=button("Annuler ce rangement",act("ranger/annuler",{id:p.id}),"secondary");b.title="Remet chaque fichier à sa place d'avant";bar.append(b)}
    box.append(bar);
  }
  const NAMES={deplacer:"Déplacé",deplacer_plusieurs:"Déplacés",supprimer:"Mis à la corbeille",ecrire_fichier:"Écrit",lire_fichier:"Lu",lire_lignes:"Lu",lister:"Liste ouverte",annuler:"Annulé",apprendre:"Appris",copier:"Copié",creer_dossier:"Dossier créé"};
  async function journal(){
    const r=await plus("acces/journal?q="+encodeURIComponent($("journal-query").value)),mark={faite:"✓",erreur:"⚠",refusee:"✗",prevue:"○"},word={erreur:"échec",refusee:"refusé par toi",prevue:"à blanc, rien n'a changé"},shown=new Set();
    $("journal-list").replaceChildren(...(r.rows.length?r.rows.map(x=>{
      const row=noteItem((mark[x.state]||"•")+" "+(NAMES[x.action]||x.action.replaceAll("_"," "))+(x.what?" : "+x.what:""),when(x.at)+" · "+x.who+(word[x.state]?" · "+word[x.state]:""));
      if(r.undo.includes(x.id)&&!shown.has(x.id)){shown.add(x.id);const b=button("Annuler",async()=>{if(!confirm("Annuler tous les changements de fichiers de ce "+x.who+" ?"))return;await attempt("acces-feedback",()=>plus(x.who==="rangement"?"acces/ranger/annuler":"agent/undo",{id:x.id}));await load(true);await journal()},"secondary");b.title="Remet les fichiers comme avant ce "+x.who;row.append(b)}
      return row}):[el("p","hint","Aucune action notée.")]));
  }
  function draw(force){
    const {learner:l,sorter:s,...rest}=data,key=JSON.stringify(rest);learner(l);sorter(s);if(!force&&key===seen)return;seen=key;
    const all=data.drives.filter(d=>d.kind!=="réseau"),total=data.on&&all.length&&all.every(d=>data.places.some(p=>p.path===d.path));
    $("acces-total").checked=!!total;$("acces-state").textContent=total?"Accès total":data.on?"Ouvert en partie":"Fermé";$("acces-state").classList.toggle("off",!data.on);
    $("acces-shut").classList.toggle("hidden",!data.on);$("acces-reopen").classList.toggle("hidden",data.on||!data.places.length);
    $("acces-drives").replaceChildren(...data.drives.filter(d=>!data.places.some(p=>p.path===d.path)).map(d=>{const b=button("Ouvrir "+d.path+" ("+go(d.free)+" libres"+(d.kind!=="local"?", "+d.kind:"")+")",act("add",{path:d.path}),"secondary");b.title="Atlas pourra lire et ranger ce disque";return b}));
    $("acces-places").replaceChildren(...(data.places.length?data.places.map(place):[el("p","hint","Aucun lieu ouvert.")]));
    $("acces-guards").replaceChildren(...data.protections.map(guard));
  }
  async function load(force){data=await plus("acces");draw(force)}
  $("acces-total").onchange=async()=>{const on=$("acces-total").checked;
    if(on&&!confirm("Ouvrir tous les disques de ce PC à Atlas ?\n\nIl pourra lire et ranger tes fichiers. Les protections cochées restent actives.")){$("acces-total").checked=false;return}
    if(!await post("total",{on}))load(true).catch(()=>{})};
  $("acces-shut").onclick=act("switch",{on:false});$("acces-reopen").onclick=act("switch",{on:true});
  $("acces-form").addEventListener("submit",async e=>{e.preventDefault();if(await post("add",{path:$("acces-path").value}))$("acces-path").value=""});
  $("apprendre-start").onclick=act("apprendre",{});$("apprendre-stop").onclick=act("stop",{});$("apprendre-pause").onclick=act("pause",()=>({paused:!$("apprendre-pause").dataset.on}));
  for(const [id,k] of [["apprendre-code","code"],["apprendre-images","images"],["apprendre-fiches","fiches"]])$(id).onchange=()=>post("config",{[k]:$(id).checked});
  $("apprendre-pcs").onchange=()=>{const on=$("apprendre-pcs").checked;
    if(on&&!confirm("Laisser tes PC reliés aider ?\n\nLe texte de tes documents sera envoyé à tes PC du Mini-datacenter, par la liaison chiffrée, pour écrire leurs fiches. Jamais à un téléphone ni à un service en ligne.")){$("apprendre-pcs").checked=false;return}
    post("config",{pcs:on})};
  $("apprendre-max").onchange=()=>post("config",{max:Number($("apprendre-max").value)});
  $("ranger-form").addEventListener("submit",e=>{e.preventDefault();planId="";post("ranger",{path:$("ranger-folder").value,deep:$("ranger-deep").checked})});$("ranger-stop").onclick=act("ranger/stop",{});
  let wait=null;$("journal-query").oninput=()=>{clearTimeout(wait);wait=setTimeout(()=>journal().catch(dialogError),300)};$("journal-panel").addEventListener("toggle",()=>{if($("journal-panel").open)journal().catch(dialogError)});
  $("journal-clear").onclick=async()=>{if(!confirm("Effacer la liste des actions ? Les changements restent annulables dans chaque travail."))return;await post("journal/effacer",{});journal().catch(dialogError)};
  $("access-open").addEventListener("click",()=>{load(true).catch(dialogError);clearInterval(timer);timer=setInterval(()=>{if(!$("access-dialog").open){clearInterval(timer);return}load().catch(()=>{})},2000)});
  // Dans « Confier un travail » : couper une protection pour ce travail seulement.
  async function cuts(){
    data=await plus("acces");$("agent-guards").classList.toggle("hidden",!data.on);
    $("agent-cuts").replaceChildren(...data.protections.map(p=>{const l=el("label","memory-toggle"),c=el("input"),t=el("span","","Couper : "+p.label);c.type="checkbox";c.value=p.id;c.disabled=!p.on;c.checked=!p.on;t.append(el("small","",p.on?p.why:"Déjà coupée pour tous les travaux, dans « Accès d'Atlas »."));l.append(c,t);return l}));
  }
  $("agent-open").addEventListener("click",()=>cuts().catch(()=>{}));
  return {cut:()=>[...$("agent-cuts").querySelectorAll("input:checked:not(:disabled)")].map(c=>c.value),reset:()=>cuts().catch(()=>{})};
})();
