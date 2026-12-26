// Dans l'aperçu seulement, jamais dans la page téléchargée (v0.45.0) : retouche à la souris et contrôle de la lisibilité.
// Ce cadre est isolé : il ne voit ni Atlas, ni les fichiers, ni Internet. Il décrit chaque geste à l'atelier, qui modifie le code.
(()=>{
  const A=window.ATELIER,tell=m=>parent.postMessage({atelier:true,...m},"*"),root=document.documentElement;
  const INLINE=new Set(["B","STRONG","I","EM","U","SMALL","SPAN","BR","A","SUP","SUB","MARK","CODE","SVG"]);
  let on=false,current=null,before="",ui=null;
  const num=n=>Number(n.dataset.a);
  const op=(kind,valeur,more)=>{
    if(!current)return;
    // Le texte tapé part d'abord : sinon l'action rechargerait la page sans lui.
    if(kind!=="texte"&&current.isContentEditable&&current.innerHTML!==before){before=current.innerHTML;op("texte",before)}
    tell({type:"op",y:scrollY,page:location.hash,op:{do:kind,n:num(current),valeur,...more}});
  };
  const simple=n=>!n.matches("img,figure,[data-image],form,input,textarea,select,hr,table,video,canvas")&&[...n.children].every(c=>INLINE.has(c.tagName.toUpperCase())&&!c.matches(".btn"))&&n.textContent.trim();
  function build(){
    const host=document.createElement("div");host.style.cssText="all:initial;position:fixed;z-index:2147483647;inset:auto auto 10px 10px;max-width:calc(100vw - 20px)";
    const s=host.attachShadow({mode:"open"});
    s.innerHTML=`<style>:host{color-scheme:light}*{box-sizing:border-box}.b{font:14px/1.3 system-ui,"Segoe UI",sans-serif;background:#fff;color:#14272c;border:1px solid #9fb0b3;border-radius:12px;box-shadow:0 8px 30px #0005;padding:8px;display:flex;flex-wrap:wrap;gap:5px;align-items:center}
      .b[hidden],.p[hidden]{display:none}button,label{font:inherit;min-height:34px;padding:6px 10px;border:1px solid #c6d2d4;border-radius:8px;background:#f3f7f7;color:inherit;cursor:pointer;display:inline-flex;align-items:center;gap:6px}button:hover,label:hover{background:#dcebe9}button:focus-visible,label:focus-within{outline:3px solid #0b7a6b}
      .p{flex-basis:100%;display:flex;flex-wrap:wrap;gap:5px;padding-top:7px;border-top:1px solid #d5dfe0;max-height:190px;overflow:auto}.p button svg{width:20px;height:20px}input[type=color]{width:34px;height:24px;padding:0;border:0;background:none}input[type=file]{width:1px;height:1px;opacity:0;position:absolute}.n{font-weight:700;padding:0 6px}</style><div class="b" role="toolbar" aria-label="Retouche"><span class="n"></span><span class="a" style="display:contents"></span><div class="p" hidden></div></div>`;
    document.body.append(host);ui={host,name:s.querySelector(".n"),acts:s.querySelector(".a"),pop:s.querySelector(".p"),box:s.querySelector(".b")};
    // Le clic sur la barre ne doit pas enlever le curseur du texte avant l'action.
    s.addEventListener("mousedown",e=>{if(!e.target.closest("label,input"))e.preventDefault()});
  }
  const style=document.createElement("style");style.textContent=`.atelier-on [data-a]{cursor:pointer}.atelier-on [data-a]:hover{outline:2px dashed #0b7a6b;outline-offset:2px}.atelier-ici{outline:3px solid #0b7a6b!important;outline-offset:3px!important}.atelier-on [contenteditable]{cursor:text}`;document.head.append(style);
  const btn=(label,fn,title)=>{const b=document.createElement("button");b.type="button";b.textContent=label;if(title)b.title=title;b.addEventListener("click",fn);return b};
  const NAMES={H1:"Titre",H2:"Titre",H3:"Titre",P:"Texte",A:"Lien",IMG:"Image",FIGURE:"Image",SECTION:"Bloc",ARTICLE:"Carte",HEADER:"En-tête",FOOTER:"Pied de page",MAIN:"Page",LI:"Ligne",FORM:"Formulaire",BUTTON:"Bouton",DETAILS:"Question",I:"Icône",NAV:"Menu"};
  const COLORS=[["Du style",""],["Accent","accent"],["Blanc","#ffffff"],["Noir","#14161a"]],GROUNDS=[["Aucun",""],["Bande","bande"],["Accent","bouton"],["Carte","carte"]];
  function open(rows){ui.pop.replaceChildren(...rows);ui.pop.hidden=false}
  function colorRow(kind,list){
    const l=document.createElement("label"),i=document.createElement("input");i.type="color";i.value="#0b7a6b";i.addEventListener("change",()=>op(kind,i.value));l.append("Autre couleur",i);
    return [...list.map(([t,v])=>btn(t,()=>op(kind,v))),l];
  }
  function photo(){
    const l=document.createElement("label"),i=document.createElement("input");i.type="file";i.accept="image/png,image/jpeg,image/webp,image/gif";l.append("Ma photo…",i);
    i.addEventListener("change",async()=>{
      const f=i.files[0];if(!f)return;
      try{const m=await createImageBitmap(f),k=Math.min(1,1600/Math.max(m.width,m.height)),c=document.createElement("canvas");c.width=Math.max(1,Math.round(m.width*k));c.height=Math.max(1,Math.round(m.height*k));c.getContext("2d").drawImage(m,0,0,c.width,c.height);
        op("image",c.toDataURL("image/webp",.84))}catch{tell({type:"erreur",texte:"Cette image ne s'ouvre pas. Essaie un JPEG ou un PNG."})}
    });return l;
  }
  function select(n){
    leave();if(!n)return;
    current=n;n.classList.add("atelier-ici");if(!ui)build();ui.box.hidden=false;ui.pop.hidden=true;
    const picture=n.matches("img,figure,[data-image]")&&!n.matches("figure:has(blockquote)"),icone=n.matches("[data-icone]:not([data-image])"),acts=[];
    ui.name.textContent=picture?"Image":NAMES[n.tagName]||"Élément";
    if(picture)acts.push(btn("Changer l'image",()=>open([photo(),...Object.entries(A.motifs).map(([k,t])=>btn(t,()=>op("image",k,{graine:String(Math.floor(Math.random()*1e6))})))])),btn("Décrire",()=>{const v=prompt("Que montre cette image ? (lu à voix haute aux personnes qui ne la voient pas)","");if(v)op("alt",v)}));
    if(icone)acts.push(btn("Changer l'icône",()=>open(Object.entries(A.icones).map(([k,v])=>{const b=btn("",()=>op("icone",k),k);b.setAttribute("aria-label",k);b.innerHTML=v;return b}))));
    if(!picture&&!icone){acts.push(btn("Couleur",()=>open(colorRow("couleur",COLORS))),btn("Fond",()=>open(colorRow("fond",GROUNDS))))}
    if(n.tagName==="A")acts.push(btn("Lien",()=>{const v=prompt("Adresse du lien (https://…, #partie, e-mail ou téléphone)",n.getAttribute("href")||"");if(v!==null)op("lien",/^[^\s@/:]+@[^\s@]+$/.test(v.trim())?"mailto:"+v.trim():/^\+?[\d .]{8,}$/.test(v.trim())?"tel:"+v.replace(/[ .]/g,""):v.trim())}));
    acts.push(btn("Monter",()=>op("monter")),btn("Descendre",()=>op("descendre")),btn("Dupliquer",()=>op("dupliquer")),btn("Supprimer",()=>op("supprimer")));
    const up=n.parentElement?.closest("[data-a]:not(body)");if(up)acts.push(btn("Élargir",()=>select(up),"Choisir le bloc qui contient cet élément"));
    acts.push(btn("Fermer",()=>select(null)));ui.acts.replaceChildren(...acts);
    if(!picture&&!icone&&simple(n)){before=n.innerHTML;n.contentEditable="true";n.focus({preventScroll:true})}
    tell({type:"choix",n:num(n)});
  }
  function leave(){
    const n=current;if(!n)return;
    if(n.isContentEditable){n.removeAttribute("contenteditable");if(n.innerHTML!==before)op("texte",n.innerHTML)}
    n.classList.remove("atelier-ici");current=null;if(ui)ui.box.hidden=true;
  }
  function pick(t){
    let n=t.closest?.("[data-a]");if(!n||n===document.body)return null;
    const icon=t.closest("[data-icone]:not([data-image])");if(icon?.dataset.a)return icon;
    const picture=t.closest("figure[data-a],[data-image][data-a]");if(picture&&!t.closest("figcaption,blockquote,cite"))return picture;
    while(INLINE.has(n.tagName)&&n.tagName!=="A"&&n.parentElement?.closest("[data-a]")&&simple(n.parentElement))n=n.parentElement.closest("[data-a]");
    return n;
  }
  addEventListener("click",e=>{
    if(!on||ui&&e.composedPath().includes(ui.host))return;
    if(current?.isContentEditable&&current.contains(e.target))return e.preventDefault();
    // Le menu et le bouton clair / sombre servent toujours à se déplacer.
    if(e.target.closest("header nav a[href^='#'],.mode"))return;
    e.preventDefault();e.stopPropagation();select(pick(e.target));
  },true);
  addEventListener("submit",e=>{if(on){e.preventDefault();e.stopPropagation()}},true);
  addEventListener("keydown",e=>{
    if(!on||!current)return;
    if(e.key==="Escape"){e.preventDefault();select(null)}
    if(e.key==="Enter"&&!e.shiftKey&&current.isContentEditable&&/^(H\d|A|BUTTON|B|DT|DD|LI|SUMMARY|STRONG|CITE)$/.test(current.tagName)){e.preventDefault();select(null)}
  },true);
  addEventListener("paste",e=>{if(current?.isContentEditable){e.preventDefault();document.execCommand("insertText",false,e.clipboardData.getData("text/plain"))}},true);

  // --- Contrôle ---
  const pen=document.createElement("canvas").getContext("2d",{willReadFrequently:true});
  function color(css){pen.clearRect(0,0,1,1);pen.fillStyle="#000";pen.fillStyle=css;pen.fillRect(0,0,1,1);const d=pen.getImageData(0,0,1,1).data;return {hex:"#"+[d[0],d[1],d[2]].map(x=>x.toString(16).padStart(2,"0")).join(""),a:d[3]/255}}
  const lum=h=>{const v=[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4);return .2126*v[0]+.7152*v[1]+.0722*v[2]};
  const ratio=(a,b)=>{const [x,y]=[lum(a),lum(b)].sort((p,q)=>q-p);return (x+.05)/(y+.05)};
  function ground(n){
    for(let e=n;e;e=e.parentElement){const s=getComputedStyle(e);if(s.backgroundImage!=="none"&&!(e===document.body&&root.hasAttribute("data-atlas")))return null;const c=color(s.backgroundColor);if(c.a>.95)return c.hex;if(c.a>.05)return null}
    return "#ffffff";
  }
  const TODO=/^(00( |$)|Ton adresse|Code postal et ville|Colle ici|Son prénom|Son rôle|Ta réponse|Une phrase qu|Prénom$|Ce que compte ce chiffre|Un (deuxième|troisième) chiffre|Première offre|Ce qui est compris|Un titre qui dit|Deux ou trois phrases|Le bouton$|Légende$)|à compléter|^prix$/i;
  function look(){
    const out=[],seen=new Set(),wide=innerWidth,add=(genre,n,more)=>{const k=genre+n?.dataset.a;if(!n?.dataset.a||seen.has(k))return;seen.add(k);out.push({genre,n:num(n),extrait:n.textContent.trim().replace(/\s+/g," ").slice(0,60),...more})};
    let spill=null;
    for(const n of document.body.querySelectorAll("[data-a]")){
      const box=n.getBoundingClientRect(),s=getComputedStyle(n);if(!box.width||!box.height||s.visibility==="hidden")continue;
      const own=[...n.childNodes].some(c=>c.nodeType===3&&c.textContent.trim());
      if(own){
        const g=ground(n),c=color(s.color);
        if(g&&c.a>.9){const size=parseFloat(s.fontSize),need=size>=24||size>=18.6&&Number(s.fontWeight)>=700?3:4.5,r=ratio(c.hex,g);if(r<need-.05)add("contraste",n,{fond:g,texte:c.hex,rapport:Math.round(r*10)/10})}
        if(n.scrollWidth>n.clientWidth+2&&/hidden|clip/.test(s.overflowX)&&s.display!=="inline"&&n!==document.body)add("coupe",n);
        if(TODO.test(n.textContent.trim()))add("completer",n);
      }
      if((box.right>wide+2||box.left<-2)&&s.position!=="fixed"&&!(spill&&spill.contains(n))){
        let held=false;for(let e=n.parentElement;e&&e!==document.body;e=e.parentElement)if(getComputedStyle(e).overflowX!=="visible"){held=true;break}
        if(!held){add("deborde",n);spill=n}
      }
      if(wide<500&&n.matches("button,.btn,[class*=button],input,select")&&box.height<38&&s.display!=="inline")add("petit",n);
      if(n.tagName==="IMG"&&!n.getAttribute("alt"))add("description",n.closest("figure[data-a]")||n);
      if(n.tagName==="A"&&["","#",null].includes(n.getAttribute("href")))add("lien",n);
    }
    return out;
  }
  function check(mode){
    if(root.hasAttribute("data-atlas"))root.dataset.mode=mode;root.dataset.anim="non";
    const freeze=document.createElement("style");freeze.textContent="*,*::before,*::after{transition:none!important;animation:none!important}";document.head.append(freeze);
    const pages=[...document.querySelectorAll("main[data-page]")];let out=[];
    if(pages.length>1)for(const p of pages){for(const q of pages)q.classList.toggle("ici",p===q);out.push(...look())}else out=look();
    if(!document.querySelector("h1"))out.push({genre:"titre",n:null,extrait:""});
    return out;
  }
  addEventListener("message",e=>{
    if(e.source!==parent||!e.data||e.data.atelier!==true)return;const m=e.data;
    if(m.type==="retouche"){if(!m.on)leave();on=!!m.on;root.classList.toggle("atelier-on",on);if(!on&&ui)ui.box.hidden=true}
    if(m.type==="place"){if(m.page&&location.hash!==m.page)location.hash=m.page;requestAnimationFrame(()=>{if(m.y!==undefined)scrollTo({top:m.y,behavior:"instant"});if(on&&m.n!==undefined){const n=document.querySelector(`[data-a="${Number(m.n)}"]`);if(n)select(n)}})}
    if(m.type==="montre"){const n=document.querySelector(`[data-a="${Number(m.n)}"]`);if(n){const p=n.closest("main[data-page]:not(.ici)");if(p)location.hash=p.id;setTimeout(()=>{n.scrollIntoView({block:"center"});n.classList.add("atelier-ici");setTimeout(()=>{if(n!==current)n.classList.remove("atelier-ici")},2200)},60)}}
    if(m.type==="bilan")tell({type:"bilan",id:m.id,problemes:check(m.mode)});
  });
  const ready=()=>tell({type:"pret"});document.fonts?.ready?document.fonts.ready.then(ready,ready):ready();
})();
