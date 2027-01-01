"use strict";
// Mes ajouts (v0.89.0) : les fonctions qu'Atlas s'ajoute. Chacune vit dans un cadre isolé. Utilise app.js et agent.js ($, el, button, iconButton, plus, agentPanel, programPanel).
const ajouts=(()=>{
  const WORDS={travail:["Atlas écrit","loaded"],essai:["Atlas essaie","loaded"],pret:["À essayer","tested"],rate:["Pas réussi","warn"]};
  let rows=[],seen="",timer=0,frame=null,current=null;const probing=new Set();
  const say=(t,bad)=>{$("extras-feedback").textContent=t||"";$("extras-feedback").classList.toggle("warning-text",!!bad)};
  const act=work=>async()=>{say("");try{await work()}catch(e){say(e.message,true)}};
  const dark=()=>{const c=getComputedStyle(document.body).backgroundColor.match(/[\d.]+/g)||[255,255,255];return c[0]*.3+c[1]*.59+c[2]*.11<128};
  const post=async(path,body)=>take(await plus("ajouts/"+path,body));
  function take(r){rows=r.rows;const key=JSON.stringify(rows);if(key!==seen){seen=key;draw()}work();return r}

  function makeFrame(r,cls,title){
    const f=el("iframe",cls);f.setAttribute("sandbox","allow-scripts allow-forms");f.referrerPolicy="no-referrer";f.title=title;f.src=r.url;return f}   // « sandbox » : le navigateur lui donne son propre processus, et une boucle sans fin ne fige pas Atlas

  // --- L'essai automatique : cadre caché, champs et boutons. Sans réponse, la page tourne sans fin.
  // Un cadre caché, jusqu'à ce que « read » rende une valeur ou que le temps passe.
  const hidden=(r,ms,read)=>new Promise(done=>{
    const f=makeFrame(r,"extra-probe","Essai automatique");f.setAttribute("aria-hidden","true");f.tabIndex=-1;
    const end=v=>{removeEventListener("message",hear);clearTimeout(late);f.remove();done(v)};
    const hear=e=>{const v=e.source===f.contentWindow?read(e.data):null;if(v)end(v)};
    const late=setTimeout(()=>end(null),ms);
    addEventListener("message",hear);document.body.append(f)});
  async function probe(row){
    if(probing.has(row.id+row.digest))return;probing.add(row.id+row.digest);
    try{
      const r=await plus("ajouts/open",{id:row.id,draft:true,trial:true});
      // Après une page sans fin, son processus peut rester occupé : la page suivante n'y démarre pas, et ce n'est pas sa faute.
      for(let i=0;i<8&&!await hidden({url:"/ajout/libre"},4000,m=>m==="libre");i++)await new Promise(ok=>setTimeout(ok,3000));
      const problems=await hidden(r,15000,m=>m?.ajout===r.token&&m.type==="bilan"&&(Array.isArray(m.fautes)?m.fautes.map(String):["Bilan illisible."]))
        ||["La page ne répond plus : il y a sans doute une boucle sans fin, ou une attente trop longue."];
      await post("report",{id:row.id,digest:r.digest,problems});
    }catch(e){console.warn("Essai :",e.message)}finally{probing.delete(row.id+row.digest)}
  }
  function work(){
    for(const r of rows)if(r.state==="essai")probe(r);
    clearTimeout(timer);if(rows.some(r=>r.state==="travail"||r.state==="essai"))timer=setTimeout(load,2500)}
  const load=()=>plus("ajouts").then(take).catch(()=>{clearTimeout(timer);timer=setTimeout(load,10000)});

  // --- Un ajout ouvert par la personne
  async function open(id,draft=false){
    const r=await plus("ajouts/open",{id,draft,dark:dark()}),f=makeFrame(r,"",r.name);current={...r,id};frame=f;
    $("extra-title").textContent=r.name;$("extra-note").textContent=draft?"Version à essayer. Elle travaille sur une copie de ses données.":rows.find(x=>x.id===id)?.about||"";
    $("extra-bar").classList.toggle("hidden",!draft);$("extra-feedback").textContent="";$("extra-place").replaceChildren(f);
    if(!$("extra-dialog").open)$("extra-dialog").showModal()}
  $("extra-dialog").addEventListener("close",()=>{$("extra-place").replaceChildren();frame=current=null});
  addEventListener("message",async e=>{
    const m=e.data,c=current;if(!frame||e.source!==frame.contentWindow||!m||m.ajout!==c.token)return;
    const tell=t=>{$("extra-feedback").textContent=t;$("extra-note").textContent=t};
    if(m.type==="ecrire"&&!c.draft)plus("ajouts/write",{id:c.id,data:String(m.donnees)}).catch(x=>tell(x.message));
    if(m.type==="avertir")tell(String(m.texte));
    if(m.type==="erreur")tell("Cet ajout a un problème : "+String(m.texte));
    if(m.type==="demander"){const back=x=>e.source.postMessage({ajout:c.token,type:"reponse",n:m.n,...x},"*");
      try{back({texte:(await plus("ajouts/ask",{id:c.id,text:String(m.texte)})).text})}catch(x){back({erreur:x.message})}}
  });
  $("extra-install").onclick=async()=>{const c=current;try{await post("install",{id:c.id,digest:c.digest});$("extra-dialog").close();say("« "+c.name+" » est installé : il est dans le menu « Assistant ».")}catch(e){$("extra-feedback").textContent=e.message}};
  $("extra-later").onclick=()=>$("extra-dialog").close();

  // --- La page
  function item(r){
    const box=el("article","extra"+(r.installed&&!r.on?" off":"")),head=el("div","extra-head"),bar=el("div","button-row"),busy=r.state==="travail"||r.state==="essai",w=WORDS[r.state]||(r.on?["En service","tested"]:["Éteint","off"]);
    head.append(el("strong","",r.name),el("span","pill "+w[1],w[0]));box.append(head);
    if(r.about)box.append(el("p","",r.about));if(r.ask)box.append(el("p","hint","Changement demandé : "+r.ask));if(r.said)box.append(el("p","hint"+(r.state==="rate"?" warning-text":""),r.said));
    const add=(t,work,cls,title)=>{const b=button(t,act(work),cls);if(title)b.title=title;bar.append(b)};
    if(r.state==="pret")add(r.installed?"Essayer le changement":"Essayer",()=>open(r.id,true),"primary","Ouvre cette version. Tu l'installes ensuite si elle te va");
    if(busy)add("Arrêter",()=>post("stop",{id:r.id}),"secondary danger");
    if(r.installed){if(r.on)add("Ouvrir",()=>open(r.id),r.state==="pret"?"secondary":"primary");
      add(r.on?"Éteindre":"Rallumer",()=>post("switch",{id:r.id,on:!r.on}),"secondary",r.on?"Il quitte le menu. Rien n'est effacé":"");}
    if(!busy){
      if(r.state==="rate")add("Réessayer",()=>post("start",{id:r.id,goal:r.ask||r.goal}),r.installed?"secondary":"primary","L'IA recommence depuis le début");
      add("Changer…",()=>change(r,box),"secondary","Demande une modification. La version en service reste jusqu'à ton clic");
      if(r.back)add("Version d'avant",()=>post("back",{id:r.id}),"secondary","Échange avec la version précédente");
      if(r.installed&&r.state)add("Abandonner le changement",()=>post("discard",{id:r.id}),"secondary");
      add("Supprimer",async()=>{if(confirm("Supprimer « "+r.name+" » et ce qu'il a gardé ? C'est définitif."))await post("delete",{id:r.id})},"secondary danger")}
    box.append(bar);return box}
  function change(r,box){
    if(box.querySelector("form"))return;const f=el("form","button-row"),i=el("input");i.maxLength=2000;i.required=true;i.minLength=5;i.placeholder="Ex. Ajoute un bouton pause";i.setAttribute("aria-label","Changement voulu pour "+r.name);
    const go=el("button","primary","Envoyer");f.append(i,go);f.onsubmit=e=>{e.preventDefault();act(()=>post("start",{id:r.id,goal:i.value}))()};box.append(f);i.focus()}
  function draw(){
    const typing=$("extras-list").contains(document.activeElement)&&document.activeElement.tagName==="INPUT";
    const on=rows.filter(r=>r.installed&&r.on),ready=rows.filter(r=>r.state==="pret").length;
    $("extras-nav").replaceChildren(...on.slice(0,12).map(r=>{const b=button(r.name,()=>open(r.id).catch(e=>show().then(()=>say(e.message,true))),"nav");b.title=r.about||"Un de tes ajouts";return b}));
    $("extras-count").textContent=ready;$("extras-count").classList.toggle("hidden",!ready);
    if(typing){seen="";return}
    $("extras-list").replaceChildren(...(rows.length?rows.map(item):[el("p","hint","Aucun ajout pour l'instant. Décris une fonction, ou écris dans la discussion « ajoute un minuteur à Atlas ».")]))}
  const show=()=>{if(!$("extras-dialog").open)$("extras-dialog").showModal();return load()};
  const start=async goal=>{await show();say("");try{await post("start",{goal});$("extras-goal").value=""}catch(e){$("extras-goal").value=goal;say(e.message,true)}};
  async function core(goal){
    if(!confirm("Atlas va copier son programme et travailler dans la copie. Il te demandera ton accord avant de lancer des commandes. Rien ne sera installé sans toi. Commencer ?"))return;
    const r=await plus("programme/evolve",{goal});$("extras-dialog").close();await agentPanel.show(r.run)}
  $("extras-open").onclick=()=>{say("");show()};
  $("extras-form").onsubmit=e=>{e.preventDefault();start($("extras-goal").value)};
  $("extras-core").onclick=act(()=>core($("extras-goal").value));
  $("extras-program").onclick=()=>{$("extras-dialog").close();programPanel.show()};

  /** Boutons sous le plan, dans la discussion. */
  function card(o){
    const bar=el("div","button-row"),note=el("span","hint"),go=work=>async()=>{note.textContent="";try{await work()}catch(e){note.textContent=e.message}};
    if(o.open)bar.append(button("Ouvrir",go(()=>open(o.open)),"primary"));
    else{const mod=button(o.way==="module"?"Commencer":"Plutôt un module à part",go(()=>start(o.goal)),o.way==="module"?"primary":"secondary"),prog=button(o.way==="module"?"Plutôt modifier le programme":"Commencer",go(()=>core(o.goal)),o.way==="module"?"secondary":"primary");
      mod.title="Une page à part, essayée puis installée par toi";prog.title="Une copie du programme d'Atlas, testée puis installée par toi";bar.append(...(o.way==="module"?[mod,prog]:[prog,mod]))}
    bar.append(note);return bar}
  load();
  return {card,open,show,load};
})();
