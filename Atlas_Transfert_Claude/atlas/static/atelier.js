"use strict";
// Atelier des pages web (v0.45.0). Le serveur local modifie le code de la page ; ici, seulement les boutons et l'aperçu.
// L'aperçu est un cadre isolé : ses messages décrivent un geste, et le serveur vérifie chaque valeur avant de l'écrire.
const atelier=(()=>{
  const self={fresh:null},works=new Map();          // contenu d'origine -> {now, undo, redo, info}
  let lists=null,job=Promise.resolve(),item=null,place=null,edit=false,checks=0,fields=false;
  const id=n=>$("atelier-"+n),work=()=>item&&works.get(item.content);
  const chatId=()=>state.chat??0;
  const fail=e=>{id("erreur").textContent=e.message||String(e);id("erreur").classList.remove("hidden")},calm=()=>id("erreur").classList.add("hidden");
  const store=k=>{try{return localStorage.getItem(k)}catch{return null}},keep=(k,v)=>{try{localStorage.setItem(k,v)}catch{}};

  // --- Ce que le reste d'Atlas utilise ---
  const text=a=>a.kind==="html"&&works.get(a.content)?.now||a.content;
  const finished=async a=>(await api("/api/page/finie",{contenu:await kept(a.content)})).contenu;
  /** Code à enregistrer : la version retouchée si elle existe, même après un redémarrage d'Atlas. */
  async function kept(content){
    if(works.has(content))return works.get(content).now;
    const r=await api("/api/page/ouvrir",{original:content,chat:chatId()});return r.retouchee?r.contenu:content;
  }
  async function show(a){
    lists??=await api("/api/page");await job.catch(()=>{});
    const known=works.get(a.content),same=item===a;
    if(!same){place=null;edit=false;calm();for(const d of ["design","ajouter","controle"])drawer(d,false);id("trois").classList.add("hidden")}
    const r=known?await api("/api/page/garder",{original:a.content,contenu:known.now,chat:0}):await api("/api/page/ouvrir",{original:a.content,chat:chatId()});
    if(art.current!==a)return r;
    item=a;if(!known)works.set(a.content,{now:r.contenu,undo:[],redo:[],start:r.contenu});
    render(r);
    if(self.fresh===a.content){self.fresh=null;if(r.kit&&!r.retouchee&&store("atlas-trois")!=="0")versions().catch(fail)}
    return r;
  }
  function toggle(on){id("root").classList.toggle("hidden",!on);if(!on){id("trois").classList.add("hidden");if(!art.current)item=null}}

  // --- Modifier ---
  /** Une modification à la fois : chaque geste part de la version que le précédent a produite. */
  function queue(run){const a=item;job=job.catch(()=>{}).then(async()=>{if(item!==a||!a)return;try{calm();await run(work())}catch(e){fail(e)}});return job}
  function change(...ops){
    return queue(async w=>{
      const r=await api("/api/page/changer",{original:item.content,contenu:w.now,ops,chat:chatId()});
      if(r.contenu===w.now)return;
      w.undo.push(w.now);if(w.undo.length>60)w.undo.shift();w.redo=[];load(w,r);
    });
  }
  function load(w,r){w.now=r.contenu;render(r);if(art.current===item&&!art.code)$("artifact-frame").src=r.url}
  const travel=(from,to)=>queue(async w=>{
    if(!w[from].length)return;const next=w[from].at(-1),r=await api("/api/page/garder",{original:item.content,contenu:next,chat:chatId()});
    w[from].pop();w[to].push(w.now);load(w,r);
  });
  const setting=values=>change({do:"reglage",valeurs:values});
  const say=m=>$("artifact-frame").contentWindow?.postMessage({atelier:true,...m},"*");

  function options(select,rows){select.replaceChildren(...Object.entries(rows).map(([v,t])=>new Option(t,v)))}
  function render(r){
    const w=work();w.info=r;w.url=r.url;fields=true;
    if(!id("styles").childElementCount){
      id("styles").append(...lists.styles.map(s=>{
        const b=button("",()=>setting({style:s.id}));b.dataset.style=s.id;b.title=s.nom+" : "+s.pour;
        const c=el("span","atelier-teintes");c.append(...s.couleurs.map(x=>{const i=el("i");i.style.background=x;return i}));b.append(c,el("strong","",s.nom));return b}));
      options(id("hero"),lists.heros);options(id("mode"),lists.modes);options(id("police"),lists.polices);options(id("fond"),lists.fonds);options(id("page-modele"),lists.modeles);
      id("blocs").append(...Object.entries(lists.blocs).map(([k,[name,help]])=>{const b=button(name,()=>{place={end:true,page:id("page").value?"#"+id("page").value:""};change({do:"bloc",nom:k,page:id("page").value||null})});b.title=help;return b}));
    }
    for(const b of id("styles").children)b.setAttribute("aria-pressed",r.kit&&b.dataset.style===r.style);
    id("hero").value=r.hero;id("mode").value=r.mode;id("police").value=r.police;id("fond").value=r.fond;id("anim").checked=r.anim;
    id("accent").value=r.accent||r.palette.accent;id("second").value=r.second||r.palette.band;id("couleurs-style").disabled=!r.accent&&!r.second;
    for(const n of ["hero","mode","police","fond","anim","accent","second","logo"])id(n).disabled=!r.kit;
    id("origine").disabled=w.now===w.start&&!r.retouchee&&!w.undo.length;
    const page=id("page").value;id("ou").classList.toggle("hidden",r.pages.length<2);
    id("page").replaceChildren(...r.pages.map(p=>new Option(p.titre,p.id)));if(r.pages.some(p=>p.id===page))id("page").value=page;
    id("pages").replaceChildren(...(r.pages.length>1?r.pages:[]).map((p,i)=>{const row=el("div");row.append(el("span","",p.titre));if(i){const b=button("Retirer",()=>change({do:"retirer-page",id:p.id}));b.title="Retirer cette page du site. « Annuler » la remet";row.append(b)}return row}));
    id("mail-ligne").classList.toggle("hidden",r.mail===null);if(document.activeElement!==id("mail"))id("mail").value=r.mail||"";
    id("annuler").disabled=!w.undo.length;id("retablir").disabled=!w.redo.length;id("retouche").setAttribute("aria-pressed",edit);
    id("ia").disabled=state.busy;id("versions").disabled=false;fields=false;
    const run=++checks;id("bilan").textContent="Contrôler";id("controle").classList.remove("bien","points");w.problems=null;
    if(!id("tiroir-controle").classList.contains("hidden"))problems();
    if(r.kit||!id("tiroir-controle").classList.contains("hidden"))setTimeout(()=>{if(run===checks&&item&&!art.code)check().catch(()=>{})},900);
  }

  // --- Tiroirs ---
  function drawer(name,open){
    for(const [n,b] of [["design","style"],["ajouter","ajouter"],["controle","controle"]]){const on=n===name&&open;id("tiroir-"+n).classList.toggle("hidden",!on);id(b).setAttribute("aria-expanded",on)}
  }
  const flip=name=>{calm();id("trois").classList.add("hidden");drawer(name,id("tiroir-"+name).classList.contains("hidden"))};

  // --- Trois versions ---
  async function versions(){
    const a=item,w=work();drawer("design",false);
    const r=await api("/api/page/versions",{contenu:w.now});if(item!==a||art.current!==a)return;
    id("auto").checked=store("atlas-trois")!=="0";
    id("trois-liste").replaceChildren(...r.versions.map(v=>{
      const b=el("button","atelier-carte");b.type="button";b.title="Garder le style « "+v.nom+" »";const f=el("iframe");f.setAttribute("sandbox","");f.tabIndex=-1;f.title="Version "+v.nom;f.src=v.url;
      const box=el("span","atelier-vue");box.append(f);b.append(box,el("strong","",v.nom));
      b.addEventListener("click",()=>{id("trois").classList.add("hidden");setting(v.valeurs)});return b}));
    id("trois").classList.remove("hidden");
  }

  // --- Contrôle : deux cadres cachés, ordinateur sombre et téléphone clair ---
  const TEXTS={contraste:["Texte peu lisible","sa couleur est trop proche du fond"],deborde:["Dépasse de l'écran","sur téléphone ou sur ordinateur"],coupe:["Texte coupé","il ne tient pas dans son cadre"],petit:["Bouton trop petit","difficile à toucher sur un téléphone"],
    description:["Photo sans description","clique dessus avec « Retoucher », puis « Décrire »"],lien:["Lien qui ne mène nulle part","choisis son adresse avec « Retoucher »"],completer:["Texte à compléter","c'est un exemple posé par Atlas"],titre:["Pas de titre principal","la page n'a pas de grand titre"]};
  const FIXABLE=new Set(["contraste","deborde","petit"]);
  function probe(url,width,mode){
    return new Promise(done=>{
      const f=el("iframe","atelier-sonde");f.setAttribute("sandbox","allow-scripts");f.setAttribute("aria-hidden","true");f.tabIndex=-1;f.style.width=width+"px";
      const end=v=>{removeEventListener("message",hear);clearTimeout(late);f.remove();done(v)};
      const hear=e=>{if(e.source!==f.contentWindow||e.data?.atelier!==true)return;if(e.data.type==="pret")f.contentWindow.postMessage({atelier:true,type:"bilan",id:width,mode},"*");if(e.data.type==="bilan")end(Array.isArray(e.data.problemes)?e.data.problemes.slice(0,200):[])};
      const late=setTimeout(()=>end(null),8000);addEventListener("message",hear);f.src=url;document.body.append(f);
    });
  }
  async function check(){
    const w=work(),run=checks;if(!w)return;id("bilan").textContent="Contrôle…";
    const both=await Promise.all([probe(w.url,390,"clair"),probe(w.url,1280,"sombre")]);if(run!==checks||work()!==w)return;
    if(both.includes(null)){id("bilan").textContent="Contrôler";w.problems=null;problems("Le contrôle n'a pas abouti : la page met trop de temps à s'afficher.");return}
    const seen=new Set();w.problems=both.flat().filter(p=>TEXTS[p.genre]&&!seen.has(p.genre+p.n)&&seen.add(p.genre+p.n));
    const bad=w.problems.length;id("bilan").textContent=bad?bad+(bad>1?" points":" point"):"Lisible";id("controle").classList.toggle("bien",!bad);id("controle").classList.toggle("points",!!bad);problems();
  }
  function problems(note){
    const w=work(),list=w?.problems;id("corriger").disabled=!list?.some(p=>FIXABLE.has(p.genre));
    if(!list){id("problemes").replaceChildren(el("p","hint",note||"Contrôle en cours, sur ordinateur et sur téléphone, en clair et en sombre…"));return}
    if(!list.length){id("problemes").replaceChildren(el("p","","✓ Textes lisibles, rien ne dépasse, sur ordinateur comme sur téléphone."));return}
    id("problemes").replaceChildren(...list.slice(0,40).map(p=>{const row=el("div","atelier-probleme"),t=el("div");t.append(el("strong","",TEXTS[p.genre][0]),el("small","",(p.extrait?"« "+String(p.extrait).slice(0,60)+" » : ":"")+TEXTS[p.genre][1]));row.append(t);
      if(Number.isInteger(p.n)){const b=button("Montrer",()=>say({type:"montre",n:p.n}));b.title="Aller à cet endroit de la page";row.append(b)}return row}));
  }

  // --- Couleurs d'une image : lues ici, l'image ne quitte pas cette fenêtre ---
  async function colorsOf(file){
    const url=await new Promise((ok,no)=>{const r=new FileReader();r.onload=()=>ok(r.result);r.onerror=()=>no(Error("Image illisible."));r.readAsDataURL(file)});
    const img=new Image();img.src=url;await img.decode().catch(()=>{throw Error("Cette image ne s'ouvre pas. Essaie un PNG ou un JPEG.")});
    const c=document.createElement("canvas"),k=Math.min(1,96/Math.max(img.naturalWidth||96,img.naturalHeight||96));c.width=Math.max(1,Math.round((img.naturalWidth||96)*k));c.height=Math.max(1,Math.round((img.naturalHeight||96)*k));
    const g=c.getContext("2d");g.drawImage(img,0,0,c.width,c.height);const d=g.getImageData(0,0,c.width,c.height).data,bins=new Map();
    for(let i=0;i<d.length;i+=4){
      if(d[i+3]<128)continue;const [r,v,b]=[d[i],d[i+1],d[i+2]],hi=Math.max(r,v,b),lo=Math.min(r,v,b),key=(r>>4)*256+(v>>4)*16+(b>>4);
      const x=bins.get(key)||[0,0,0,0,0];x[0]+=r;x[1]+=v;x[2]+=b;x[3]++;x[4]+=.06+(hi?(hi-lo)/hi:0)*(hi/255);bins.set(key,x);     // une couleur vive compte plus qu'un gris
    }
    const out=[];
    for(const x of [...bins.values()].sort((p,q)=>q[4]-p[4])){const rgb=[0,1,2].map(i=>Math.round(x[i]/x[3]));if(out.every(o=>Math.hypot(...o.map((v,i)=>v-rgb[i]))>70))out.push(rgb);if(out.length===6)break}
    if(!out.length)throw Error("Cette image est vide ou transparente.");
    return out.map(o=>"#"+o.map(v=>v.toString(16).padStart(2,"0")).join(""));
  }
  function swatches(list){
    id("tirees").replaceChildren(...list.map(h=>{const b=button("",()=>setting({accent:h}));b.style.background=h;b.title="Prendre "+h+" comme couleur principale";b.setAttribute("aria-label",b.title);return b}));
  }

  // --- Boutons ---
  const on=(n,fn,type="click")=>id(n).addEventListener(type,fn);
  on("style",()=>flip("design"));on("ajouter",()=>flip("ajouter"));on("controle",()=>{flip("controle");if(!id("tiroir-controle").classList.contains("hidden")){problems();if(!work()?.problems)check().catch(fail)}});
  on("versions",()=>id("trois").classList.contains("hidden")?versions().catch(fail):id("trois").classList.add("hidden"));on("trois-fermer",()=>id("trois").classList.add("hidden"));
  on("auto",()=>keep("atlas-trois",id("auto").checked?"1":"0"),"change");
  on("retouche",()=>{edit=!edit;id("retouche").setAttribute("aria-pressed",edit);if(edit){drawer("design",false);id("trois").classList.add("hidden")}say({type:"retouche",on:edit})});
  on("annuler",()=>travel("undo","redo"));on("retablir",()=>travel("redo","undo"));
  on("tel",()=>{const t=document.querySelector(".artifact-body").classList.toggle("telephone");id("tel").setAttribute("aria-pressed",t)});
  for(const n of ["hero","mode","police","fond"])on(n,()=>setting({[n]:id(n).value}),"change");
  on("anim",()=>setting({anim:id("anim").checked}),"change");for(const n of ["accent","second"])on(n,()=>setting({[n]:id(n).value}),"change");
  on("couleurs-style",()=>setting({accent:"",second:""}));
  on("logo",async()=>{const f=id("logo").files[0];id("logo").value="";if(!f)return;try{calm();const c=await colorsOf(f);swatches(c);await setting({accent:c[0],second:c[1]||""})}catch(e){fail(e)}},"change");
  on("site-lire",async()=>{const url=id("site").value.trim();if(!url)return fail(Error("Écris l'adresse du site."));const b=id("site-lire");b.disabled=true;b.textContent="Lecture du site…";
    try{calm();const r=await api("/api/page/ambiance",{adresse:url});await setting(r)}catch(e){fail(e)}finally{b.disabled=false;b.textContent="Reprendre l'ambiance"}});
  on("origine",()=>{if(!confirm("Retirer toutes tes retouches et revenir à la page écrite par l'IA ?"))return;queue(async w=>{const r=await api("/api/page/garder",{original:item.content,contenu:"",origine:true,chat:chatId()});w.undo.push(w.now);w.redo=[];load(w,r)})});
  on("page-ajouter",async()=>{const name=id("page-nom").value.trim();if(!name)return fail(Error("Donne un nom à la page."));const before=work().now;await change({do:"page",titre:name,modele:id("page-modele").value});if(work().now!==before){id("page-nom").value="";const p=work().info.pages.at(-1);place={page:"#"+p.id,y:0}}});
  on("mail-ok",()=>change({do:"mail",valeur:id("mail").value.trim()}));
  on("zip",async()=>{const b=id("zip");b.disabled=true;try{calm();const r=await api("/api/page/site",{contenu:work().now});await downloadBlob(r.name,b64ToBlob(r.data),{bundle:true})}catch(e){fail(e)}finally{b.disabled=false}});
  on("corriger",()=>{const list=(work().problems||[]).filter(p=>FIXABLE.has(p.genre));change({do:"corriger",problemes:list})});on("relancer",()=>{const w=work();w.problems=null;problems();checks++;check().catch(fail)});
  on("ia",async()=>{
    try{
      const w=work(),list=[...new Set((w.problems||[]).map(p=>TEXTS[p.genre][0].toLowerCase()))],bytes=new TextEncoder().encode(w.now.replace(/data:image\/[\w+]+;base64,[A-Za-z0-9+/=]+/g,"photo"));
      const name=(w.info.titre||"page").normalize("NFD").replace(/[^\w -]/g,"").trim().slice(0,40)+".html";
      await attachFiles([new File([bytes],name||"page.html",{type:"text/html"})]);
      $("prompt").value="Améliore cette page web : textes plus vivants et plus précis, sections mieux ordonnées. Garde les informations exactes"+(w.info.kit?", l'attribut data-atlas et les réglages de <html>":"")+". Rends la page entière."+(list.length?" Règle aussi : "+list.join(", ")+".":"");$("prompt").dispatchEvent(new Event("input"));$("prompt").focus();
    }catch(e){fail(e)}
  });
  addEventListener("message",e=>{
    if(!item||e.source!==$("artifact-frame").contentWindow||e.data?.atelier!==true)return;const m=e.data;
    if(m.type==="pret"){const p=place;place=null;if(edit)say({type:"retouche",on:true});if(p)say({type:"place",page:p.page,y:p.end?1e7:p.y,n:p.n})}
    else if(m.type==="op"&&edit&&m.op&&typeof m.op==="object"){const o=m.op;place={y:Number(m.y)||0,page:String(m.page||""),n:o.do==="supprimer"||o.do==="monter"||o.do==="descendre"||o.do==="texte"?undefined:o.n};change({do:String(o.do),n:o.n,valeur:String(o.valeur??""),graine:o.graine})}
    else if(m.type==="erreur")fail(Error(String(m.texte).slice(0,200)));
  });
  Object.assign(self,{text,finished,kept,show,toggle});
  return self;
})();
