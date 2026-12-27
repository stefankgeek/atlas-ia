"use strict";
// Le noyau (v0.49.0) : ce PC au centre, tes appareils autour. Utilise app.js et agent.js ($, el, svgEl, button, api, when, plural).
(()=>{
  const KIND={telephone:"smartphone",tablette:"smartphone",mini:"circuit",nas:"hard-drive",portable:"app-window",pc:"monitor",serveur:"server-cog"},MAX=8;
  const known=v=>typeof v==="number",percent=v=>known(v)?Math.round(v)+" %":"–",short=n=>String(n||"").replace(/^llama\.cpp\/(sur-ce-pc\/|reparti\/)?/,"").split("/").pop();
  /** Anneau de charge : la part mesurée est pleine. Sans mesure, l'anneau reste vide. */
  function ring(x,y,r,value,cls){
    const g=svgEl("g",{class:"core-ring "+cls}),round=2*Math.PI*r;g.append(svgEl("circle",{cx:x,cy:y,r,class:"back"}));
    if(known(value))g.append(svgEl("circle",{cx:x,cy:y,r,class:"front"+(value>=90?" high":""),"stroke-dasharray":`${round*Math.min(100,value)/100} ${round}`,transform:`rotate(-90 ${x} ${y})`}));
    return g;
  }
  /** Le dessin est refait toutes les 3 secondes : chaque animation reprend là où l'horloge l'a menée, sans à-coup. */
  function moving(node,seconds,shift=0){node.style.animationDuration=seconds+"s";node.style.animationDelay=-((performance.now()/1000+shift*seconds)%seconds)+"s";return node}
  /** Des signaux qui courent le long d'un lien. ``back`` : de l'appareil vers le PC. */
  function sparks(path,n,seconds,size,back){return Array.from({length:n},(_,i)=>{const c=svgEl("circle",{r:size,class:"core-spark"+(back?" back":"")});c.style.offsetPath=`path("${path}")`;return moving(c,seconds,i/n)})}
  const FLOW={calcule:[[3,1.5,0],[2,2.1,1]],pret:[[1,3.6,0]],telecommande:[[1,3.2,1]],expert:[[1,3.2,1]]};
  const load=d=>d.gpu??d.cpu??d.atlas;
  function describe(d){return d.name+" : "+d.label.toLowerCase()+(d.work?", "+d.work:"")+(known(d.cpu)?", processeur "+percent(d.cpu):"")+(known(d.gpu)?", carte graphique "+percent(d.gpu):"")+(known(d.atlas)?", Atlas y utilise "+percent(d.atlas)+" du processeur":"")}
  function picture(d,big){
    const W=big?520:220,H=big?300:112,cx=W/2,cy=H/2,svg=svgEl("svg",{viewBox:`0 0 ${W} ${H}`,class:"core-svg","aria-hidden":"true"}),core=big?34:17,cell=big?21:11,shown=d.devices.slice(0,MAX),extra=d.devices.length-shown.length;
    const links=svgEl("g"),cells=svgEl("g"),n=shown.length,back=svgEl("g",{class:"core-back"});
    if(big)for(const [rx,ry,s] of [[186,98,40],[120,64,28]])back.append(moving(svgEl("ellipse",{cx,cy,rx,ry,class:"core-orbit"}),s));
    if(big)for(let i=0;i<26;i++)back.append(moving(svgEl("circle",{cx:14+(i*.618034%1)*492,cy:12+(i*.754878%1)*276,r:1+i%3*.5,class:"core-star"}),3+i%4,i*.37%1));
    shown.forEach((row,i)=>{
      const a=(n===2?0:-Math.PI/2+(n%2?0:Math.PI/n))+2*Math.PI*i/n,x=cx+Math.cos(a)*(big?186:84),y=cy+Math.sin(a)*(big?98:39),bend=big?26:11,mx=(cx+x)/2-Math.sin(a)*bend,my=(cy+y)/2+Math.cos(a)*bend,path=`M${cx} ${cy}Q${mx} ${my} ${x} ${y}`;
      links.append(svgEl("path",{d:path,class:"core-link "+row.state}));
      for(const [k,s,to] of FLOW[row.state]||[])links.append(...sparks(path,k,s,big?3:1.7,to));
      const g=svgEl("g",{class:"core-cell "+row.state}),size=cell*1.05;g.append(svgEl("title",{},describe(row)),svgEl("circle",{cx:x,cy:y,r:cell-(big?4:2),class:"body"}),ring(x,y,cell,load(row),"cell"),svgEl("use",{href:"#i-"+(KIND[row.kind]||"monitor"),x:x-size/2,y:y-size/2,width:size,height:size}));
      if(row.state==="calcule")g.append(moving(svgEl("circle",{cx:x,cy:y,r:cell+(big?6:3),class:"core-spin"}),1.4));
      if(big)g.append(svgEl("text",{x,y:y<cy-20?y-cell-8:y+cell+15,class:"name"},row.name.length>20?row.name.slice(0,19)+"…":row.name));
      cells.append(g);
    });
    const middle=svgEl("g",{class:"core-pc"+(d.pc.busy?" busy":"")});
    middle.append(svgEl("title",{},`Ce PC : processeur ${percent(d.pc.cpu)}, carte graphique ${percent(d.pc.gpu)}`),svgEl("circle",{cx,cy,r:core+(big?15:9),class:"halo"}),svgEl("circle",{cx,cy,r:core,class:"body"}),ring(cx,cy,core+(big?5:3),d.pc.cpu,"cpu"),ring(cx,cy,core+(big?12:7),d.pc.gpu,"gpu"),moving(svgEl("circle",{cx,cy,r:core+(big?19:11),class:"core-turn"}),d.pc.busy?5:22),...(d.pc.busy?[0,.5].map(s=>moving(svgEl("circle",{cx,cy,r:core+(big?19:11),class:"core-wave"}),2.6,s)):[]),svgEl("text",{x:cx,y:cy+(big?6:4),class:"pc"},"PC"));
    svg.append(back,links,cells,middle);if(extra>0)svg.append(svgEl("text",{x:W-4,y:H-4,class:"extra"},"+ "+extra));
    return svg;
  }
  function count(d){return!d.connected?"Aucun appareil connecté":plural(d.connected,"connecté")+(d.computing?" · "+plural(d.computing,"calcule","calculent"):"")}
  function who(w){return[w.agent&&"Agent "+w.agent,w.skills.length&&(w.skills.length>1?"Skills ":"Skill ")+w.skills.join(", ")].filter(Boolean).join(" · ")}
  function now(d){const w=d.work.find(w=>w.agent||w.skills.length)||d.work[0];return w?who(w)||w.what:"Au repos"}
  function meter(name,value){const r=el("div","core-meter"),bar=el("i"),b=el("b");b.style.width=(known(value)?Math.min(100,value):0)+"%";if(value>=90)b.className="high";bar.append(b);r.append(el("span","",name),bar,el("strong","",percent(value)));return r}
  function card(title,state,label,text,meters){
    const c=el("div","core-card"),head=el("div","core-head"),pill=el("span","core-state "+state,label);head.append(el("strong","",title),pill);c.append(head);if(text)c.append(el("p","",text));
    const rows=meters.filter(m=>known(m[1]));if(rows.length){const box=el("div","core-meters");box.append(...rows.map(m=>meter(...m)));c.append(box)}return c;
  }
  const HELP={telecommande:"La page d'Atlas est ouverte, mais le partage est arrêté sur cet appareil : ton PC fait tout le travail. Pour qu'il calcule aussi, appuie sur « Utiliser sa puissance ».",
    pret:"Il prête sa puissance et attend un travail.",expert:"Son propre Atlas peut répondre à une question du tien."};
  function text(d){
    if(d.state==="a_relier")return(d.system||"")+(d.online?", visible en ce moment":", Tailscale y est coupé : allume-le sur l'appareil")+". Atlas ne le connaît pas encore : relie-le avec le code.";
    if(d.asked&&d.via==="telephone"&&(d.state==="telecommande"||d.state==="absent"))return d.state==="absent"?"Demande prête. Ouvre la page d'Atlas sur le téléphone, puis touche « Prêter sa puissance ».":"Demande envoyée. Sur le téléphone, touche « Prêter sa puissance ».";
    if(d.state==="absent")return(d.seen?"Vu le "+when(d.seen)+". ":"")+(d.via==="telephone"?"La page d'Atlas est fermée ou en veille sur le téléphone.":"Il est éteint, ou Atlas n'y tourne pas.");
    return d.work?d.work+(known(d.progress)?" · "+Math.round(d.progress*100)+" %":""):HELP[d.state]||"";
  }
  function detail(d){
    $("core-picture").replaceChildren(picture(d,true));$("core-count").textContent=count(d);
    const works=d.work.map(w=>{const r=el("div","note-item"),t=el("div");t.append(el("strong","",w.what),el("small","",[who(w)||"Sans agent ni skill",w.model&&"IA "+short(w.model),w.waiting&&"attend ta réponse"].filter(Boolean).join(" · ")));r.append(t);return r});
    $("core-works").replaceChildren(...(works.length?works:[el("p","hint",d.last?"Rien en ce moment. Dernière réponse, le "+when(d.last.end)+" : "+(who(d.last)||"sans agent ni skill")+(d.last.model?" · IA "+short(d.last.model):"")+".":"Rien en ce moment.")]));
    const pc=card("Ce PC","principal","Le centre","Il répond et partage le travail.",[["CPU",d.pc.cpu],["GPU",d.pc.gpu],["RAM",d.pc.ram],["VRAM",d.pc.vram]]);
    $("core-devices").replaceChildren(pc,...d.devices.map(x=>{
      const c=card(x.name,x.state,x.label,text(x),[["CPU",x.cpu],["GPU",x.gpu],["RAM",x.ram],["Atlas",x.atlas]]);
      if(x.facts?.length){const f=x.facts.join(" · ");c.append(el("p","core-facts",f[0].toUpperCase()+f.slice(1)+"."))}
      if(known(x.atlas))c.append(el("p","core-facts","« Atlas » est la part du processeur du téléphone utilisée par ce calcul. Android et iOS ne donnent pas à une page le reste de l'usage, ni la mémoire libre."));
      if(x.via==="telephone"&&!x.asked&&(x.state==="telecommande"||x.state==="absent")){const row=el("div","button-row");row.append(button("Utiliser sa puissance",async()=>{try{await api("/api/parc/demander",{id:x.id.slice(4)});last="";await refresh()}catch(e){$("core-count").textContent=e.message}},"secondary"));c.append(row)}
      return c;
    }));
    $("core-empty").classList.toggle("hidden",d.devices.length>0);
  }
  let busy=false,last="";
  async function refresh(){
    if(busy||document.hidden)return;busy=true;
    try{
      const d=await api("/api/noyau"),key=JSON.stringify(d);if(key===last)return;last=key;
      $("core-mini").replaceChildren(picture(d,false));$("core-line").textContent=count(d);$("core-now").textContent=now(d);
      $("core-open").title=[count(d),now(d),...d.devices.map(describe),"Clique pour le détail."].join("\n");
      if($("core-dialog").open)detail(d);
    }catch{last="";$("core-line").textContent="Mesure indisponible";$("core-now").textContent=""}
    finally{busy=false}
  }
  $("core-open").onclick=()=>{$("core-dialog").showModal();last="";refresh()};
  for(const [id,target] of [["core-phone","phone-open"],["core-parc","parc-open"]])$(id).onclick=()=>{$("core-dialog").close();$(target).click()};
  refresh();setInterval(refresh,3000);document.addEventListener("visibilitychange",refresh);
})();
