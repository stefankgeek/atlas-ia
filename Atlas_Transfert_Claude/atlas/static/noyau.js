"use strict";
// Le noyau (v0.49.0) : l'activité d'Atlas en 3D au-dessus des charges (v0.59.0), et la liste des appareils. Utilise neural.js, app.js et agent.js ($, el, button, api, when, plural).
(()=>{
  const known=v=>typeof v==="number",percent=v=>known(v)?Math.round(v)+" %":"–",short=n=>String(n||"").replace(/^llama\.cpp\/(sur-ce-pc\/|reparti\/)?/,"").split("/").pop();
  function describe(d){return d.name+" : "+d.label.toLowerCase()+(d.work?", "+d.work:"")}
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
    $("core-count").textContent=count(d);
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
      $("core-line").textContent=count(d);$("core-now").textContent=now(d);
      $("core-open").title=[count(d),now(d),...d.devices.map(describe),"Clique pour voir Atlas travailler en grand."].join("\n");
      if($("core-dialog").open)detail(d);
    }catch{last="";$("core-line").textContent="Mesure indisponible";$("core-now").textContent=""}
    finally{busy=false}
  }
  // La même vue 3D partout : réduite dans le menu, moyenne dans la fenêtre du noyau, entière dans Atlas ou dans sa propre fenêtre.
  NeuralLive.view($("core-mini"),{mini:true});
  let whole=null,middle=null;
  async function separate(){
    try{const r=await api("/api/neural/window",{});if(r.window){$("neural-dialog").close();return}}catch{}
    if(window.open("/neural","atlas-neural-live","popup,width=1280,height=820"))$("neural-dialog").close();else dialogError("La fenêtre n'a pas pu s'ouvrir. La vue reste disponible ici, dans Atlas.");
  }
  function big(){if($("core-dialog").open)$("core-dialog").close();$("neural-dialog").showModal();whole=NeuralLive.mount($("neural-root"),{separate,close:()=>$("neural-dialog").close(),devices:()=>{$("neural-dialog").close();list()},help:$("neural-info")})}
  function list(){$("core-dialog").showModal();middle||=NeuralLive.view($("core-picture"));last="";refresh()}
  $("neural-dialog").addEventListener("close",()=>{$("neural-dialog").append($("neural-info"));whole?.destroy();whole=null});
  $("core-dialog").addEventListener("close",()=>{middle?.destroy();middle=null});
  $("core-open").onclick=big;$("neural-open").onclick=big;$("core-list-open").onclick=list;$("core-big").onclick=big;$("core-window").onclick=separate;
  for(const [id,target] of [["core-phone","phone-open"],["core-parc","parc-open"]])$(id).onclick=()=>{$("core-dialog").close();$(target).click()};
  refresh();setInterval(refresh,3000);document.addEventListener("visibilitychange",refresh);
})();
