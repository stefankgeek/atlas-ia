"use strict";
// « Configuration » (v0.68.0) : puissance du PC, apprentissages, horaire, « Extrême » et ce qui travaille en ce moment. Utilise app.js et voisins.js ($, el, button, api, onSwitch, powerSlider).
(()=>{
  const KEYS=["cpu","gpu","ram"],KINDS=["web","site"],LOAD=[["Processeur","cpu"],["Carte graphique","gpu"],["Mémoire vive","ram"],["Mémoire vidéo","vram"]];
  const SAID={auto:"Aucune limite n'est posée : chaque écran garde ses propres réglages. Choisis un profil ou bouge un curseur : les trois valeurs s'appliquent aussitôt.",silencieux:"Atlas se fait oublier : il travaille plus lentement, et ton PC chauffe moins.",
    equilibre:"Atlas prend la moitié du processeur et de la mémoire, et laisse souffler la carte graphique.",puissant:"Atlas va presque au maximum. Garde ce profil pour les moments où tu ne te sers pas du PC.",perso:"Tes propres valeurs. Elles s'appliquent dans tout Atlas."};
  const NAMES={silencieux:"Silencieux",equilibre:"Équilibré",puissant:"Puissant"};
  let data=null,busy=false,lend=null;
  const dialog=$("power-dialog"),say=t=>{$("power-feedback").textContent=t||""};
  const held=i=>i.dataset.moving==="1";
  function put(input,value){if(held(input))return;input.value=value;show(input)}
  function show(i){const out=i.closest(".power").querySelector("output");out.textContent=i.value+" %";i.setAttribute("aria-valuetext",i.value+" %")}
  /** Un curseur ne revient pas en arrière pendant que la personne le tient. */
  function slide(input,done){
    input.addEventListener("input",()=>{input.dataset.moving="1";show(input)});
    input.addEventListener("change",async()=>{await done(Number(input.value));delete input.dataset.moving;if(data)draw(data)});
  }
  async function send(change){
    say("");
    try{draw(data=await api("/api/puissance",change))}catch(e){say(e.message);$("learning-power-note").textContent=$("site-power-note").textContent=e.message;await load()}
  }
  function drawLearning(){
    const c=data.config,note=c.extreme?"« Extrême » est allumé : ce réglage attend qu'il soit coupé.":!data.measured?"Atlas ne sait mesurer ton activité que sous Windows : ici, l'apprentissage n'attend pas.":"";
    for(const k of KINDS)for(const box of ["power-"+k,(k==="web"?"learning":"site")+"-power"]){
      $(box+"-idle").checked=c.learning[k].idle;$(box+"-idle").disabled=c.extreme;$(box+"-intensity").disabled=c.extreme;put($(box+"-intensity"),c.learning[k].intensity);
    }
    for(const id of ["learning-power-note","site-power-note"])$(id).textContent=note;
  }
  function draw(d){
    const c=d.config,s=c.schedule,hours=d.source==="horaire";
    drawLearning();
    for(const b of $("power-profiles").querySelectorAll("button"))b.setAttribute("aria-pressed",String(b.dataset.profile===c.profile));
    $("power-text").textContent=SAID[c.profile];
    for(const k of KEYS)put($("power-"+k),c[k]);
    $("power-sliders").classList.toggle("power-free",c.profile==="auto");
    $("power-source").textContent=hours?"Horaire en cours, "+(s.start_hour===s.end_hour?"toute la journée":"jusqu'à "+s.end_hour+" h")+" : le profil « "+NAMES[s.profile]+" » remplace ces réglages (processeur "+d.values.cpu+" %, carte graphique "+d.values.gpu+" %, mémoire "+d.values.ram+" %).":"";
    $("power-source").classList.toggle("hidden",!hours);
    $("power-extreme").textContent=c.extreme?"Couper Extrême":"Extrême";$("power-extreme").classList.toggle("on",c.extreme);$("power-extreme").setAttribute("aria-pressed",String(c.extreme));$("power-extreme").disabled=c.paused;
    const nothing=!d.ready.web&&!d.ready.site;
    $("power-extreme-note").textContent=c.extreme?(nothing?"Extrême est allumé, mais il n'a rien à apprendre : ajoute des thèmes et des sites dans « Apprentissage web », ou un lien dans « Apprendre un site ».":"Extrême est allumé : Atlas apprend sans pause, même quand tu te sers du PC. Windows peut ramer.")
      :c.paused?"Tout est arrêté : appuie d'abord sur « Reprendre ».":"Les deux apprentissages travaillent en permanence, même quand tu te sers du PC. Il reste allumé jusqu'à ce que tu le coupes.";
    if(!$("power-plan").contains(document.activeElement)){$("power-plan-on").checked=s.on;$("power-plan-profile").value=s.profile;$("power-plan-start").value=s.start_hour;$("power-plan-end").value=s.end_hour}
    $("power-plan-note").textContent=!s.on?"":s.start_hour===s.end_hour?"Même heure aux deux endroits : ce profil vaut toute la journée.":hours?"Ce profil est en service en ce moment.":"Il commencera à "+s.start_hour+" h.";
    $("power-load").replaceChildren(...LOAD.map(([label,k])=>{const g=d.load.gpus[0],p={cpu:d.load.cpu.percent,gpu:g?.percent,ram:d.load.ram.percent,vram:g?.vram_total&&g.vram_used!=null?100*g.vram_used/g.vram_total:null}[k],m=el("div","metric");m.append(el("strong","",p==null?"Non lisible":Math.round(p)+" %"),el("small","",label));return m}));
    $("power-works").replaceChildren(...(d.works.length?d.works.map(w=>{const li=el("li");li.append(el("strong","",w.name),el("small","",w.detail));return li}):[el("li","hint",c.paused?"Rien. Atlas ne relancera rien tout seul avant « Reprendre ». Le chat répond toujours.":"Rien en ce moment.")]));
    $("power-stop").textContent=c.paused?"Reprendre":"Tout arrêter";$("power-stop").classList.toggle("danger",!c.paused);
    $("power-error").textContent=d.error?"Un réglage n'a pas pu être appliqué : "+d.error:"";$("power-error").classList.toggle("hidden",!d.error);
    const j=d.lend,box=$("power-lend");box.classList.toggle("hidden",!j);
    if(j&&!(lend&&held(lend.input))){
      if(!lend){lend=powerSlider(j.puissance,"Ce que ce PC prête",v=>{delete lend.input.dataset.moving;return api("/api/parc/preter",{limits:{puissance:v}}).then(load,e=>say(e.message))});lend.input.addEventListener("input",()=>{lend.input.dataset.moving="1"});box.replaceChildren(lend,el("p","hint"))}
      put(lend.input,j.puissance);box.querySelector("p").textContent="Ce PC prête sa puissance à « "+j.to+" »."+(j.running?"":" Le prêt est arrêté.");
    }
  }
  async function load(){
    if(busy)return;busy=true;
    try{data=await api("/api/puissance");draw(data)}catch(e){say(e.message)}finally{busy=false}
  }
  // « Taille des fichiers » (v0.88.0) : un nombre ou « Sans limite », appliqué aussitôt.
  const SIZES=["fichier","dossier","nombre","memoire"];
  function drawSizes(r){
    for(const k of SIZES){const i=$("size-"+k),free=$("size-"+k+"-free");if(document.activeElement!==i)i.value=r.config[k]||"";i.max=r.highest[k];i.disabled=free.checked=!r.config[k];i.placeholder="Sans limite"}
    const go=x=>(x/1024**3).toFixed(1).replace(".",",")+" Go";
    $("size-room").textContent="Ce PC a "+(r.disk==null?"":go(r.disk)+" libres sur le disque"+(r.ram==null?"":" et "))+(r.ram==null?"":go(r.ram)+" de mémoire libre")+". Un fichier trop gros pour eux est refusé, même sans limite.";
  }
  async function sizes(change){
    try{drawSizes(change?await api("/api/tailles",change):await loadSizes());if(change){await loadSizes();$("size-note").textContent="Enregistré."}}
    catch(e){$("size-note").textContent=e.message;if(change)sizes()}
  }
  for(const k of SIZES){
    $("size-"+k).onchange=e=>{const v=Number(e.target.value);e.target.blur();if(v>0)sizes({[k]:v});else sizes()};
    $("size-"+k+"-free").onchange=e=>sizes({[k]:e.target.checked?0:SIZE_START[k]});
  }
  const SIZE_START={...sizeLimits};
  $("size-reset").onclick=()=>sizes({reset:true});
  loadSizes().catch(()=>{});
  window.openPower=()=>{say("");$("size-note").textContent="";dialog.showModal();load();sizes()};
  $("power-open").onclick=openPower;
  setInterval(()=>{if(dialog.open)load()},3000);
  $("power-profiles").onclick=e=>{const p=e.target.closest("button")?.dataset.profile;if(p)send({profile:p})};
  for(const k of KEYS)slide($("power-"+k),v=>send({[k]:v}));
  for(const k of KINDS)for(const box of ["power-"+k,(k==="web"?"learning":"site")+"-power"]){
    slide($(box+"-intensity"),v=>send({learning:{[k]:{intensity:v}}}));
    $(box+"-idle").onchange=e=>send({learning:{[k]:{idle:e.target.checked}}});
  }
  for(const id of ["power-plan-start","power-plan-end"])for(let h=0;h<24;h++)$(id).append(new Option(h+" h",h));
  const plan=()=>{document.activeElement?.blur();send({schedule:{on:$("power-plan-on").checked,profile:$("power-plan-profile").value,start_hour:Number($("power-plan-start").value),end_hour:Number($("power-plan-end").value)}})};
  for(const id of ["power-plan-on","power-plan-profile","power-plan-start","power-plan-end"])$(id).onchange=plan;
  $("power-extreme").onclick=()=>{
    const on=!data?.config.extreme;
    if(on&&!confirm("Allumer Extrême ? L'apprentissage web et « Apprendre un site » travailleront sans pause, jour et nuit, même quand tu te sers du PC. Windows peut ramer et le PC consomme davantage. Tes questions passent toujours en premier et la protection contre la chaleur reste active."))return;
    send({extreme:on});
  };
  $("power-stop").onclick=async()=>{$("power-stop").disabled=true;say(await stopOrResume());$("power-stop").disabled=false;load()};
  for(const b of document.querySelectorAll("[data-open-power]"))b.onclick=()=>{b.closest("dialog")?.close();openPower()};
  // Les mêmes réglages dans « Apprentissage web » et « Apprendre un site ».
  for(const id of ["learning-dialog","site-dialog"])new MutationObserver(()=>{if($(id).open)api("/api/puissance").then(d=>{data=d;drawLearning()}).catch(()=>{})}).observe($(id),{attributes:true,attributeFilter:["open"]});
})();
