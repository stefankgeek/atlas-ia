"use strict";
const $=id=>document.getElementById(id);
const token=document.querySelector('meta[name="atlas-token"]').content;
const state={chat:null,chats:[],messages:[],notes:[],busy:false,status:null,editing:null,catalogSet:false};
async function api(path,body){
  const init={headers:{"X-Local-Token":token}};
  if(body!==undefined){init.method="POST";init.headers["Content-Type"]="application/json";init.body=JSON.stringify(body)}
  const response=await fetch(path,init);
  const data=await response.json();
  if(!response.ok)throw Object.assign(Error(data.error||"Requête impossible"),{password:!!data.password,nearest:data.nearest||""});
  return data;
}
function el(tag,cls,text){const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n}
function showNotice(text){$("warning").textContent=text||"";$("warning").classList.toggle("hidden",!text)}
function popError(error){showNotice(error.message||String(error))}
function button(label,fn,cls){const b=el("button",cls,label);b.addEventListener("click",fn);return b}
// Icône SVG du jeu intégré à index.html (symboles #i-<nom>, Lucide, licence ISC).
function icon(name,cls){const NS="http://www.w3.org/2000/svg";const s=document.createElementNS(NS,"svg");s.setAttribute("class","ico"+(cls?" "+cls:""));s.setAttribute("aria-hidden","true");const u=document.createElementNS(NS,"use");u.setAttribute("href","#i-"+name);s.append(u);return s}
function iconButton(name,label,fn,cls){const b=button(label,fn,cls);b.prepend(icon(name));return b}
function dialogError(error){alert(error.message||String(error))}
function safeURL(s){try{const u=new URL(s);return (u.protocol==="https:"||u.protocol==="http:")?u.href:null}catch{return null}}
function saveFile(filename,content){
  return downloadBlob(filename,new Blob([content],{type:"text/plain;charset=utf-8"}));
}
async function copyText(content,btn){try{await navigator.clipboard.writeText(content);const before=btn.textContent;btn.textContent="Copié ✓";setTimeout(()=>btn.textContent=before,1400)}catch(e){dialogError(e)}}
function codeExtension(language){
  const ext={python:"py",py:"py",javascript:"js",js:"js",typescript:"ts",ts:"ts",powershell:"ps1",bash:"sh",sh:"sh",html:"html",css:"css",cpp:"cpp","c++":"cpp",c:"c",csharp:"cs","c#":"cs",java:"java",kotlin:"kt",rust:"rs",go:"go",sql:"sql",json:"json",yaml:"yaml",xml:"xml",lua:"lua",ruby:"rb",php:"php",swift:"swift",r:"r",dart:"dart",vhdl:"vhd",verilog:"v",assembly:"asm",arduino:"ino",matlab:"m",dockerfile:"Dockerfile",toml:"toml","objective-c":"m",fortran:"f90",cobol:"cob"};
  return ext[language.toLowerCase()]||"txt";
}
function b64ToBlob(b64){const bin=atob(b64);const bytes=new Uint8Array(bin.length);for(let i=0;i<bin.length;i++)bytes[i]=bin.charCodeAt(i);return new Blob([bytes])}
// downloadBlob(nom, blob, options) est dans telecharger.js : format, dossier, puis enregistrement par Atlas.
async function createFile(name,content,save){
  // Un format impossible à fabriquer (.doc, .rar sans WinRAR…) : Atlas propose le plus proche, au lieu d'un faux fichier.
  if(/\.html?$/i.test(name))content=await atelier.kept(content);      // page retouchée dans l'atelier
  const send=n=>api("/api/files/create",{name:n,content,save:!!save,project:currentProject()});
  try{return await send(name)}catch(e){if(!e.nearest||!confirm(e.message+"\n\nCréer « "+e.nearest+" » à la place ?"))throw e.nearest?null:e;return send(e.nearest)}
}
function fileFailed(e){if(e)dialogError(e)}      // null : la personne a refusé le format proposé
async function working(b,text,job){const before=b.textContent;b.disabled=true;b.lastChild.textContent=text;try{await job()}catch(e){fileFailed(e)}finally{b.disabled=false;if(b.textContent===text)b.lastChild.textContent=before}}
function fileBlock(name,content){
  // Bloc ```fichier:nom.ext``` écrit par le modèle : Atlas fabrique le vrai fichier (PDF, Word, Excel, archive…).
  const wrap=el("div","code-block file-block");wrap.file={name,content};const bar=el("div","code-bar");bar.append(el("span","","📄 "+name));
  const dl=button("Télécharger",()=>working(dl,"Création…",async()=>{const r=await createFile(name,content);downloadBlob(r.name,b64ToBlob(r.data))}));dl.title="Fabriquer le vrai fichier et le télécharger, tel quel ou compressé";
  const sv=button("Enregistrer dans Mes fichiers",()=>working(sv,"Création…",async()=>{const r=await createFile(name,content,true);sv.textContent="Enregistré ✓";showNotice("Fichier enregistré : "+r.path+(r.previous?" (ancienne version gardée dans "+r.previous+")":""))}));
  const c=button("Copier",()=>copyText(content,c));
  bar.append(dl,sv,c);const item=state.writing?null:panelItem("fichier:"+name,content);if(item)bar.prepend(sideButton(item));
  const text=el("pre","",content);
  if(state.writing){wrap.append(bar,text);return wrap}      // réponse en cours : le fichier n'est pas fini, pas encore de miniature
  const tiles=el("div","file-tiles made single");tiles.append(fileTile({name,content,kind:fileExt(name),excerpt:content.slice(0,700)}));wrap.append(bar,tiles);
  if(!BUILT.test(name)){wrap.append(text);if(item)shorten(wrap,text,item);return wrap}
  const more=el("details","file-source");const head=el("summary","","Voir le texte écrit par Atlas");head.title="Tout le contenu du fichier, avant sa mise en page";more.append(head,text);wrap.append(more);return wrap;
}
// Formats fabriqués par Atlas : la miniature montre le résultat, le texte de départ est replié.
const BUILT=/\.(pdf|docx|odt|rtf|epub|xlsx|ods|pptx|odp|svg|html?|zip|7z|rar|tar|t?gz|t?bz2|t?xz)$/i;
function codeBlock(lang,code){
  const f=String(lang||"").match(/^(?:fichier|file):(.+)$/i);if(f)return fileBlock(f[1].trim(),code);
  if(/^(chart|graphique)$/i.test(String(lang||"").trim()))return chartBlock(code);
  const wrap=el("div","code-block");const bar=el("div","code-bar");
  bar.append(el("span","",lang||"Code"));
  const c=button("Copier",()=>copyText(code,c));
  const d=button("Enregistrer",()=>{saveFile(codeExtension(lang)==="Dockerfile"?"Dockerfile":"programme."+codeExtension(lang),code)});d.title="Télécharger ce code : tu choisis son nom, son format et son dossier";
  bar.append(c,d);const pre=el("pre","",code);wrap.append(bar,pre);
  const item=state.writing?null:panelItem(lang,code);      // réponse en cours : le bloc n'est pas fini, il s'ouvrira à la fin
  if(item){bar.prepend(sideButton(item));shorten(wrap,pre,item)}
  const runtime=RUN_ALIASES[String(lang||"").toLowerCase()]||String(lang||"").toLowerCase();
  if(RUNNABLE.has(runtime)){
    const out=el("pre","run-output hidden");
    const r=iconButton("play","Exécuter",()=>runCode(runtime,code,out,r));r.title="Exécuter dans le bac à sable (sans Internet, sans accès à tes fichiers)";
    const st=iconButton("flask-conical","Studio",()=>toStudio(runtime,code));st.title="Créer les tests et corriger automatiquement dans le Studio autonome";
    bar.append(r,st);wrap.append(out);
  }
  return wrap;
}
const RUNNABLE=new Set(["python","javascript","typescript","c","cpp","rust","go","java","ruby","php","bash","perl","julia","r","elixir","dart","swift","haskell"]);
const RUN_ALIASES={py:"python",python3:"python",js:"javascript",node:"javascript",ts:"typescript","c++":"cpp",cc:"cpp",rs:"rust",golang:"go",rb:"ruby",sh:"bash",shell:"bash",pl:"perl",jl:"julia",ex:"elixir",exs:"elixir",hs:"haskell"};
async function runCode(runtime,code,out,btn){
  out.classList.remove("hidden");out.className="run-output";out.textContent="Exécution dans le bac à sable…";btn.disabled=true;
  try{
    const r=await api("/api/run",{language:runtime,code});
    out.classList.add(r.ok?"ok":"fail");
    out.textContent=(r.ok?"✓ Terminé":"✗ Échec"+(r.reason?" ("+r.reason+")":"")+(r.exit_code!=null?" · code "+r.exit_code:""))+" · "+r.seconds+" s · "+r.image+"\n\n"+(r.log||"(aucune sortie)");
  }catch(e){
    out.classList.add("fail");out.textContent=e.message;
    if(/absente/.test(e.message)){out.append("\n");out.append(button("Télécharger l'environnement "+runtime,async()=>{out.textContent="Téléchargement de l'image Docker (quelques minutes)…";try{await api("/api/run/prepare",{language:runtime});out.textContent="Environnement prêt : clique de nouveau sur Exécuter."}catch(x){out.textContent=x.message}},"secondary"))}
    else if(/docker/i.test(e.message)){out.append("\n");out.append(button("Vérifier & réparer",()=>$("diag-open").click(),"secondary"))}
  }finally{btn.disabled=false}
}
function toStudio(runtime,code){
  const lastUser=[...state.messages].reverse().find(m=>m.role==="user");
  $("studio-open").click();
  const pick=(n)=>{const sel=$("studio-runtime");if([...sel.options].some(o=>o.value===runtime)){sel.value=runtime;sel.dispatchEvent(new Event("change"))}else if(n>0)setTimeout(()=>pick(n-1),300)};pick(10);
  $("studio-spec").value=(("Programme demandé : "+(lastUser?lastUser.content:"")).slice(0,2500)+"\n\nPoint de départ proposé dans le chat :\n"+code).slice(0,5000);
  $("studio-spec").focus();
}
// --- Graphiques (v0.9.6) : bloc ```chart (JSON) dessiné en SVG par Atlas, sans bibliothèque ni script du modèle. ---
const CHART_COLORS=["#176c60","#e07a3f","#3d7bd9","#c9a227","#8e5cc5","#d0516b","#4a9e8c","#6b7a80"];
function niceTicks(min,max,n=5){
  if(min===max){max=min+1;min=Math.min(0,min)}
  const span=max-min,step0=span/n,mag=Math.pow(10,Math.floor(Math.log10(step0))),f=step0/mag;
  const step=(f<1.5?1:f<3?2:f<7?5:10)*mag;const lo=Math.floor(min/step)*step,hi=Math.ceil(max/step)*step;const out=[];
  for(let v=lo;v<=hi+step/2;v+=step)out.push(Math.round(v/step)*step);return out;
}
function fmtNum(v){return Math.abs(v)>=1e6?(v/1e6).toLocaleString("fr-FR",{maximumFractionDigits:1})+" M":Math.abs(v)>=1e4?(v/1e3).toLocaleString("fr-FR",{maximumFractionDigits:1})+" k":v.toLocaleString("fr-FR",{maximumFractionDigits:2})}
function svgEl(tag,attrs,text){const n=document.createElementNS("http://www.w3.org/2000/svg",tag);for(const[k,v]of Object.entries(attrs||{}))n.setAttribute(k,String(v));if(text!==undefined)n.textContent=text;return n}
function chartSpec(code){
  const s=JSON.parse(code);if(!s||typeof s!=="object")throw Error("objet JSON attendu");
  const type=String(s.type||"bar").toLowerCase();if(!["bar","line","pie"].includes(type))throw Error("type bar, line ou pie");
  const labels=(Array.isArray(s.labels)?s.labels:[]).slice(0,200).map(x=>String(x).slice(0,40));
  let series=Array.isArray(s.series)?s.series:Array.isArray(s.data)?[{name:s.title||"",data:s.data}]:[];
  series=series.slice(0,8).map((x,i)=>({name:String(x.name??("Série "+(i+1))).slice(0,40),data:(Array.isArray(x.data)?x.data:[]).slice(0,200).map(v=>{const n=Number(v);return Number.isFinite(n)?n:0})}));
  if(!labels.length||!series.length||!series.some(x=>x.data.length))throw Error("labels et series[].data obligatoires");
  return {type,title:String(s.title||"").slice(0,120),x:String(s.x||"").slice(0,60),y:String(s.y||"").slice(0,60),labels,series};
}
function drawChart(spec){
  const W=680,H=380,svg=svgEl("svg",{viewBox:`0 0 ${W} ${H}`,class:"chart-svg",role:"img","aria-label":spec.title||"Graphique",xmlns:"http://www.w3.org/2000/svg","font-family":"Segoe UI, Arial, sans-serif"});
  svg.append(svgEl("rect",{x:0,y:0,width:W,height:H,fill:"#ffffff"}));
  if(spec.title)svg.append(svgEl("text",{x:W/2,y:24,"text-anchor":"middle","font-size":15,"font-weight":600,fill:"#14272c"},spec.title));
  const legend=spec.type==="pie"?spec.labels:spec.series.map(x=>x.name);
  if(spec.type==="pie"){
    const vals=spec.labels.map((_,i)=>Math.max(0,spec.series[0].data[i]||0));const tot=vals.reduce((a,b)=>a+b,0)||1;
    const cx=230,cy=H/2+12,r=140;let a=-Math.PI/2;
    vals.forEach((v,i)=>{
      const b=a+v/tot*2*Math.PI;const large=b-a>Math.PI?1:0;const c=CHART_COLORS[i%CHART_COLORS.length];
      const path=v>=tot?svgEl("circle",{cx,cy,r,fill:c}):svgEl("path",{d:`M${cx},${cy} L${cx+r*Math.cos(a)},${cy+r*Math.sin(a)} A${r},${r} 0 ${large} 1 ${cx+r*Math.cos(b)},${cy+r*Math.sin(b)} Z`,fill:c,stroke:"#fff","stroke-width":1.5});
      path.append(svgEl("title",{},spec.labels[i]+" : "+fmtNum(v)+" ("+(v/tot*100).toLocaleString("fr-FR",{maximumFractionDigits:1})+" %)"));svg.append(path);
      if(v/tot>0.05){const m=(a+b)/2;svg.append(svgEl("text",{x:cx+r*0.62*Math.cos(m),y:cy+r*0.62*Math.sin(m)+4,"text-anchor":"middle","font-size":12,fill:"#fff","font-weight":600},Math.round(v/tot*100)+" %"))}
      a=b;
    });
    legend.slice(0,14).forEach((l,i)=>{const y=70+i*22;svg.append(svgEl("rect",{x:420,y:y-10,width:12,height:12,rx:2,fill:CHART_COLORS[i%CHART_COLORS.length]}),svgEl("text",{x:440,y,"font-size":12.5,fill:"#14272c"},l+" — "+fmtNum(vals[i]||0)))});
    return svg;
  }
  const L=70,R=20,T=spec.title?48:24,B=spec.labels.length>8?86:62,pw=W-L-R,ph=H-T-B;
  const all=spec.series.flatMap(x=>x.data);const ticks=niceTicks(Math.min(0,...all),Math.max(0,...all));
  const y0=ticks[0],y1=ticks[ticks.length-1],Y=v=>T+ph-(v-y0)/(y1-y0||1)*ph;
  for(const t of ticks){svg.append(svgEl("line",{x1:L,x2:W-R,y1:Y(t),y2:Y(t),stroke:t===0?"#9fb1b4":"#e5ecee","stroke-width":1}),svgEl("text",{x:L-8,y:Y(t)+4,"text-anchor":"end","font-size":11,fill:"#65777d"},fmtNum(t)))}
  const n=spec.labels.length,band=pw/n;
  spec.labels.forEach((l,i)=>{const x=L+band*i+band/2;const t=svgEl("text",{x,y:T+ph+16,"text-anchor":n>8?"end":"middle","font-size":11,fill:"#65777d",transform:n>8?`rotate(-35 ${x} ${T+ph+16})`:""},l.length>16?l.slice(0,15)+"…":l);svg.append(t)});
  if(spec.type==="bar"){
    const k=spec.series.length,bw=Math.max(2,Math.min(46,band*0.78/k));
    spec.series.forEach((s,j)=>s.data.slice(0,n).forEach((v,i)=>{
      const x=L+band*i+band/2-bw*k/2+bw*j,top=Y(Math.max(0,v)),h=Math.abs(Y(v)-Y(0));
      const r=svgEl("rect",{x,y:top,width:bw-1,height:Math.max(0.5,h),rx:2,fill:CHART_COLORS[j%CHART_COLORS.length]});r.append(svgEl("title",{},(s.name?s.name+" · ":"")+spec.labels[i]+" : "+fmtNum(v)));svg.append(r);
    }));
  }else{
    spec.series.forEach((s,j)=>{
      const c=CHART_COLORS[j%CHART_COLORS.length];const pts=s.data.slice(0,n).map((v,i)=>[L+band*i+band/2,Y(v),v,i]);
      svg.append(svgEl("polyline",{points:pts.map(p=>p[0]+","+p[1]).join(" "),fill:"none",stroke:c,"stroke-width":2.4,"stroke-linejoin":"round"}));
      for(const p of pts){const d=svgEl("circle",{cx:p[0],cy:p[1],r:3.5,fill:c});d.append(svgEl("title",{},(s.name?s.name+" · ":"")+spec.labels[p[3]]+" : "+fmtNum(p[2])));svg.append(d)}
    });
  }
  if(spec.y)svg.append(svgEl("text",{x:16,y:T+ph/2,"text-anchor":"middle","font-size":11.5,fill:"#65777d",transform:`rotate(-90 16 ${T+ph/2})`},spec.y));
  if(spec.x)svg.append(svgEl("text",{x:L+pw/2,y:H-8,"text-anchor":"middle","font-size":11.5,fill:"#65777d"},spec.x));
  if(spec.series.length>1)legend.forEach((l,i)=>{const x=L+i*Math.min(150,pw/legend.length);svg.append(svgEl("rect",{x,y:(spec.title?34:8),width:10,height:10,rx:2,fill:CHART_COLORS[i%CHART_COLORS.length]}),svgEl("text",{x:x+15,y:(spec.title?43:17),"font-size":11.5,fill:"#14272c"},l))});
  return svg;
}
function chartBlock(code){
  const wrap=el("div","chart-block");
  try{
    const spec=chartSpec(code);const svg=drawChart(spec);
    const bar=el("div","chart-bar");
    const dl=button("Télécharger (SVG)",()=>downloadBlob((spec.title||"graphique").replace(/[<>:"/\\|?*\x00-\x1f]/g,"_")+".svg",new Blob([new XMLSerializer().serializeToString(svg)],{type:"image/svg+xml"})),"quiet");
    const data=button("Données",()=>{pre.classList.toggle("hidden")},"quiet");const pre=el("pre","chart-data hidden",code);
    bar.append(data,dl);wrap.append(svg,bar,pre);
  }catch(e){wrap.append(el("p","meta","Graphique illisible ("+e.message+") :"),el("pre","chart-data",code))}
  return wrap;
}

// --- Markdown sûr (v0.9) : construit le DOM élément par élément, aucun HTML du modèle n'est interprété. ---
const INLINE_RE=/(`+)([\s\S]*?[^`])\1(?!`)|\\\((.+?)\\\)|\$(?![\s$])([^$\n]+?)(?<!\s)\$(?![\w$])|\*\*(?!\s)(.+?)(?<!\s)\*\*|__(?!\s)(.+?)(?<!\s)__|~~(.+?)~~|\*(?![\s*])(.+?)(?<![\s*])\*|(?<![\w\\])_(?![\s_])(.+?)(?<![\s_])_(?!\w)|\[([^\]\n]+)\]\(([^)\s]+)\)|(https?:\/\/[^\s<>()]+[^\s<>().,;:!?'"»])/g;
function mathNode(tex,display){
  const n=el(display?"div":"span",display?"math-block":"math-inline");
  if(window.katex){try{window.katex.render(tex,n,{displayMode:display,throwOnError:false,trust:false,strict:"ignore",maxSize:20,maxExpand:500,output:"htmlAndMathml"});return n}catch{}}
  n.textContent=display?tex:"$"+tex+"$";n.classList.add("math-raw");return n;
}
function inline(parent,text){
  // Expression propre à chaque appel : les appels imbriqués (gras dans un lien…) ne partagent pas lastIndex.
  const re=new RegExp(INLINE_RE.source,"g");let last=0,m;
  while((m=re.exec(text))){
    if(m.index>last)parent.append(document.createTextNode(text.slice(last,m.index)));
    if(m[1]){const t=m[2].replace(/^ (.*) $/,"$1");const c=el("code","inline",t);const sw=colorSwatch(t);if(sw){c.classList.add("color");c.prepend(sw)}parent.append(c)}
    else if(m[3]!==undefined)parent.append(mathNode(m[3],false));
    else if(m[4]!==undefined)parent.append(mathNode(m[4],false));
    else if(m[5]!==undefined||m[6]!==undefined){const s=el("strong");inline(s,m[5]??m[6]);parent.append(s)}
    else if(m[7]!==undefined){const s=el("del");inline(s,m[7]);parent.append(s)}
    else if(m[8]!==undefined||m[9]!==undefined){const s=el("em");inline(s,m[8]??m[9]);parent.append(s)}
    else if(m[10]!==undefined){const url=safeURL(m[11]);if(url){const a=el("a");a.href=url;a.target="_blank";a.rel="noopener noreferrer";inline(a,m[10]);parent.append(a)}else parent.append(document.createTextNode(m[0]))}
    else if(m[12]){const url=safeURL(m[12]);if(url){const a=el("a","",m[12]);a.href=url;a.target="_blank";a.rel="noopener noreferrer";parent.append(a)}else parent.append(document.createTextNode(m[12]))}
    last=re.lastIndex;
  }
  if(last<text.length)parent.append(document.createTextNode(text.slice(last)));
}
// v0.10.1 : pastille pour un code couleur hexadécimal (#RGB, #RGBA, #RRGGBB, #RRGGBBAA). La valeur est validée avant usage.
const HEX_COLOR=/^#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$/i;
function colorSwatch(text){const t=String(text).trim();if(!HEX_COLOR.test(t))return null;const s=el("span","swatch");s.style.backgroundColor=t;s.setAttribute("aria-hidden","true");return s}
// v0.10.1 : une cellule courte sans espace (nombre, code, « 10-20% ») ne se coupe jamais ; le tableau défile à la place.
function fitCell(cell,text){const t=String(text??"").trim();if(t&&t.length<=32&&!/\s/.test(t))cell.classList.add("nw");if(!cell.querySelector(".swatch")){const sw=colorSwatch(t);if(sw){cell.prepend(sw);cell.classList.add("has-swatch")}}}
const LIST_RE=/^(\s*)([-*+]|\d{1,9}[.)])\s+(.*)$/;
const TABLE_SEP=/^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/;
function tableCells(line){let s=line.trim();if(s.startsWith("|"))s=s.slice(1);if(s.endsWith("|")&&!s.endsWith("\\|"))s=s.slice(0,-1);return s.split(/(?<!\\)\|/).map(c=>c.trim().replace(/\\\|/g,"|"))}
function renderList(parent,items){
  // items : [{indent, ordered, start, text}] ; imbrication selon l'indentation.
  const root={el:null,indent:-1,children:parent};const stack=[];
  for(const it of items){
    while(stack.length&&it.indent<stack[stack.length-1].indent)stack.pop();
    let top=stack[stack.length-1];
    if(!top||it.indent>top.indent){
      const list=el(it.ordered?"ol":"ul");if(it.ordered&&it.start!==1)list.start=it.start;
      (top?top.lastLi:parent).append(list);top={list,indent:it.indent,lastLi:null};stack.push(top);
    }
    const li=el("li");const task=it.text.match(/^\[([ xX])\]\s+(.*)$/);
    if(task){li.className="task";li.append(el("span","task-box",task[1]===" "?"☐":"☑"),document.createTextNode(" "));inline(li,task[2])}else inline(li,it.text);
    top.list.append(li);top.lastLi=li;
  }
}
function renderText(parent,text){
  const lines=String(text).replace(/\r\n?/g,"\n").split("\n");let i=0;
  const isBlank=l=>!l.trim();
  while(i<lines.length){
    const line=lines[i];
    const fence=readFence(lines,i);
    if(fence){parent.append(codeBlock(fence.lang,fence.code));i=fence.next;continue}
    const mOpen=line.trim().match(/^(\$\$|\\\[)(.*)$/);
    if(mOpen){
      const close=mOpen[1]==="$$"?"$$":"\\]";let body=mOpen[2];
      if(body.trim().endsWith(close)&&body.trim().length>=close.length){parent.append(mathNode(body.trim().slice(0,-close.length),true));i++;continue}
      const buf=[body];let j=i+1;
      while(j<lines.length&&!lines[j].trim().endsWith(close)&&j-i<200)buf.push(lines[j++]);
      if(j<lines.length&&lines[j].trim().endsWith(close)){buf.push(lines[j].trim().slice(0,-close.length));parent.append(mathNode(buf.join("\n").trim(),true));i=j+1;continue}
    }
    if(isBlank(line)){i++;continue}
    const h=line.match(/^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$/);
    if(h){const n=el(["h2","h3","h4","h4","h5","h5"][h[1].length-1]);inline(n,h[2]);parent.append(n);i++;continue}
    if(/^\s{0,3}([-*_])(\s*\1){2,}\s*$/.test(line)){parent.append(el("hr"));i++;continue}
    if(/^\s{0,3}>/.test(line)){
      const buf=[];while(i<lines.length&&/^\s{0,3}>/.test(lines[i]))buf.push(lines[i++].replace(/^\s{0,3}>\s?/,""));
      const q=el("blockquote");renderText(q,buf.join("\n"));parent.append(q);continue;
    }
    if(line.includes("|")&&i+1<lines.length&&TABLE_SEP.test(lines[i+1])&&lines[i+1].includes("-")){
      const head=tableCells(line);const aligns=tableCells(lines[i+1]).map(c=>c.startsWith(":")&&c.endsWith(":")?"center":c.endsWith(":")?"right":"");
      i+=2;const wrap=el("div","table-wrap");const t=el("table");const th=el("thead");const tr=el("tr");
      head.forEach((c,k)=>{const cell=el("th");if(aligns[k])cell.style.textAlign=aligns[k];inline(cell,c);fitCell(cell,c.replace(/[`*_~]/g,""));tr.append(cell)});th.append(tr);t.append(th);
      const tb=el("tbody");
      while(i<lines.length&&lines[i].includes("|")&&!isBlank(lines[i])){
        const row=el("tr");tableCells(lines[i]).forEach((c,k)=>{if(k>=head.length)return;const cell=el("td");if(aligns[k])cell.style.textAlign=aligns[k];inline(cell,c);fitCell(cell,c.replace(/[`*_~]/g,""));row.append(cell)});
        tb.append(row);i++;
      }
      t.append(tb);wrap.append(t);parent.append(wrap);continue;
    }
    if(LIST_RE.test(line)){
      const items=[];
      while(i<lines.length){
        const lm=lines[i].match(LIST_RE);
        if(lm){items.push({indent:lm[1].replace(/\t/g,"    ").length,ordered:/\d/.test(lm[2]),start:parseInt(lm[2])||1,text:lm[3]});i++;continue}
        // Ligne de continuation indentée : rattachée à l'élément précédent.
        if(!isBlank(lines[i])&&/^\s{2,}\S/.test(lines[i])&&items.length){items[items.length-1].text+=" "+lines[i].trim();i++;continue}
        break;
      }
      renderList(parent,items);continue;
    }
    // Paragraphe : lignes consécutives, retours à la ligne conservés.
    const p=el("p");let first=true;
    while(i<lines.length&&!isBlank(lines[i])&&!/^\s*(```|~~~|\$\$|\\\[|#{1,6}\s|>)/.test(lines[i])&&!LIST_RE.test(lines[i])&&!(lines[i].includes("|")&&i+1<lines.length&&TABLE_SEP.test(lines[i+1]))){
      if(!first)p.append(el("br"));inline(p,lines[i]);first=false;i++;
      if(/^\s{0,3}([-*_])(\s*\1){2,}\s*$/.test(lines[i]||""))break;
    }
    if(first){inline(p,lines[i]);i++}
    parent.append(p);
  }
}
const uncensored={level:"normal",on:false,waiting:"",since:0};   // v0.22.0
// v0.11.0 : IA en ligne.
const isOnline=name=>String(name||"").startsWith("en-ligne:");
function onlineBadge(o){
  const b=el("span","online-badge",o.local?"Secours local":"En ligne · "+o.provider);
  b.title=(o.local?"Réponse de ton modèle local, à la place d'une IA en ligne.":"Réponse gratuite d'une IA en ligne, via "+o.provider+".")+(o.skipped?.length?"\nNon disponibles :\n"+o.skipped.join("\n"):"");return b;
}
/** La réponse d'avant était à côté : si celle-ci est la bonne, un clic la garde comme correction, pour la mémoire et l'entraînement. */
function keepRight(msg){
  const box=el("p","meta"),i=state.messages.indexOf(msg),asked=state.messages.slice(0,Math.max(0,i-1)).findLast(m=>m.role==="user");
  if(!asked)return box;
  const about=msg.metadata.erreur?.question||stripAttach(asked.content);   // au-dessus des « non, c'est faux » successifs
  const b=button("Cette fois c'est bon, retiens-le",async()=>{b.disabled=true;
    try{await api("/api/evolution/feedback/add",{question:about.slice(0,4000),answer:msg.content.slice(0,6000)});b.textContent="Retenu ✓"}catch(e){dialogError(e);b.disabled=false}},"quiet");
  b.title="Atlas garde ta demande et cette réponse comme correction : il la relira pour une demande proche, et elle servira à l'entraînement";
  const say=button("Donner la bonne réponse",()=>box.replaceWith(mistakes.ask(msg,about)),"quiet");say.title="Écris-la toi-même : Atlas en fait une fiche et un exercice";
  box.append("Atlas a compris que sa réponse précédente n'allait pas. ",b," ",say);return box;
}
/** v0.81.0 : le temps de chaque étape de cette réponse, et les routes d'Atlas qui ont servi. */
const STEPS={comprendre:"Comprendre la demande",recherches:"Skills et mémoire",outils:"Plugins et fiches",decision:"Décider s'il faut Internet",web:"Lire le web",chargement:"Charger l'IA",lecture:"Lire le contexte",ecriture:"Écrire",autre:"Le reste"};
function timesBox(meta){
  const d=el("details","team-box"),say=v=>v.toLocaleString("fr-FR",{maximumFractionDigits:v<10?1:0})+" s",rows=Object.keys(STEPS).filter(k=>meta.temps[k]);
  const before=rows.filter(k=>k!=="ecriture").reduce((t,k)=>t+meta.temps[k],0);
  d.append(el("summary","","Avant d'écrire : "+say(before)+(meta.routes?.length?" · route d'Atlas":"")),...rows.map(k=>el("p","meta",STEPS[k]+" : "+say(meta.temps[k]))));
  if(meta.routes?.length)d.append(el("p","meta","Routes utilisées : "+meta.routes.join(", ")));
  return d;
}
/** Détail du « Travail à plusieurs » : qui a fait quoi, et la première réponse si elle a été corrigée. */
function teamBox(t){
  const d=el("details","team-box");d.append(el("summary","",t.corrected?"Travail à plusieurs : réponse corrigée après relecture":t.steps.some(s=>s.role==="Relecture"&&s.ok)?"Travail à plusieurs : la relecture n'a signalé aucune erreur":"Travail à plusieurs : voir le détail"));
  if(t.alone)d.append(el("p","hint","La même IA a relu son propre travail. Installe une seconde IA pour une vraie relecture."));
  for(const s of t.steps){const b=el("div","team-step");b.append(el("strong","",s.role+" · "+s.model+(s.ok===true?" · réussi":s.ok===false?" · à corriger":"")+(s.seconds?" · "+s.seconds.toLocaleString("fr-FR")+" s":"")),el("pre","",s.text||"Aucun texte."));d.append(b)}
  if(t.first){const b=el("details");b.append(el("summary","","Première réponse, avant correction"),el("pre","",t.first));d.append(b)}
  return d;
}
function renderMessage(msg){
  const row=el("article","message "+msg.role);const body=el("div","message-inner");if(msg.id)row.dataset.id=msg.id;
  if(msg.role==="assistant"){
    row.append(el("div","avatar","A"));
    body.append(el("div","message-name","Atlas"+(msg.metadata?.model?" · "+msg.metadata.model:"")));
    if(msg.metadata?.online)body.lastChild.append(onlineBadge(msg.metadata.online));
    if(msg.metadata?.uncensored)body.lastChild.append(el("span","online-badge uncensored-badge"+(msg.metadata.level==="extreme"?" extreme":""),LEVEL_NAMES[msg.metadata.level]||"Non censuré"));
  }
  if(msg.role==="assistant"&&msg.metadata?.thinking)body.append(thinkingBox(msg.metadata.thinking,false));
  const txt=el("div","message-text"+(msg.role==="user"?"":" md"));
  const joined=msg.role==="user"&&Array.isArray(msg.metadata?.files)?msg.metadata.files:[];
  if(joined.length){const box=el("div","file-tiles"+(joined.length===1?" single":""));box.append(...joined.map(f=>fileTile(f)));body.append(box)}
  if(msg.role==="user")txt.textContent=joined.length?stripAttach(msg.content):msg.content;
  else if(msg.metadata?.document_natif){txt.classList.remove("md");txt.textContent=msg.content}
  else renderText(txt,msg.content);
  if(msg.metadata?.savoir)body.append(...savoir.warn(msg.metadata.savoir));
  body.append(txt);
  if(msg.metadata?.ailleurs?.length)body.append(el("p","hint",(msg.metadata.ailleurs.length>1?"Fichiers restés":"Fichier resté")+" sur « "+(msg.metadata.chez||"l'autre PC")+" » : "+msg.metadata.ailleurs.join(", ")));
  if(msg.role==="user"&&msg.id&&!state.busy){
    const bar=el("div","user-actions");const c=button("Copier",()=>copyText(stripAttach(msg.content),c),"quiet");
    bar.append(c,iconButton("pencil","Modifier",()=>editUserMessage(msg,txt,bar),"quiet"));body.append(bar);
  }
  if(msg.role==="assistant"){
    const meta=msg.metadata||{};
    if(meta.sources?.length){
      const box=el("div","sources");box.append(el("div","sources-title","Sources réellement récupérées"));
      for(const src of meta.sources){
        const url=safeURL(src.url);if(!url)continue;
        const a=el("a","source");a.href=url;a.target="_blank";a.rel="noopener noreferrer";
        a.append(el("span","",src.id),el("span","",src.title),el("small","",src.kind==="page"?"Page lue ↗":"Extrait ↗"));box.append(a);
      }
      body.append(box);
    }
    if(meta.savoir)body.append(savoir.box(meta.savoir));
    if(meta.routing)body.append(subjectLine(msg,meta.routing));
    if(meta.team)body.append(teamBox(meta.team));
    if(meta.metrics?.tokens_per_sec!=null)body.append(el("p","meta","Performance : "+meta.metrics.tokens_per_sec+" tokens/s · "+meta.metrics.total_sec+" s"));
    if(meta.temps)body.append(timesBox(meta));
    if(meta.conscience)body.append(conscience.line(msg,state.messages[state.messages.indexOf(msg)-1]));
    if(meta.kept)body.append(el("p","meta","Réponse gardée : tu l'avais approuvée, Atlas l'a redonnée sans relancer l'IA. « Régénérer » en demande une nouvelle."));
    if(meta.experts?.length)body.append(el("p","meta","Experts réseau : "+meta.experts.map(x=>x.name+" ("+(x.ok?x.model:"indisponible")+")").join(" · ")));
    if(meta.query)body.append(el("p","meta","Requête envoyée : "+meta.query));
    if(meta.skills?.length)body.append(skillChoice.line(msg));
    if(state.chat>0&&!meta.task_offer&&!meta.ajout_offer&&!meta.creation&&(meta.model||!(meta.vision_offer||meta.pcb_offer||meta.pcb||meta.pcb_ask))){
      const make=button("En faire un skill",()=>creation.fromChat(make),"quiet skill-from-chat");make.title="Atlas écrit la méthode de cette conversation et l'ajoute tout de suite. Tu peux la retirer";body.append(make);
    }
    if(meta.creation)body.append(creation.card(msg));
    if(meta.ajout_offer)body.append(ajouts.card(meta.ajout_offer));
    if(meta.task_offer)body.append(iconButton("alarm-clock","Programmer",()=>openTasks(meta.task_offer),"primary task-offer"));
    if(typeof plugins!=="undefined"){const u=plugins.used(msg),o=plugins.offer(msg);if(u)body.append(u);if(o)body.append(o)}
    if(meta.tools?.length){body.append(toolsBox(meta.tools));const shots=meta.tools.flatMap(t=>t.images||[]);if(shots.length){const box=el("div","file-tiles"+(shots.length===1?" single":""));box.append(...shots.map(f=>fileTile(f)));body.append(box)}}
    if(meta.vision_offer)body.append(visionCard(msg));
    if(meta.pcb_offer)body.append(pcb.card(msg));
    if(meta.pcb?.id)body.append(pcb.live(msg));
    if(meta.vision)body.append(el("p","meta","Image"+(meta.vision.images>1?"s":"")+" vue"+(meta.vision.images>1?"s":"")+" par le modèle "+meta.vision.model));
    if(meta.remembered)body.append(el("p","meta","Souvenir ajouté à ta mémoire personnelle : « "+meta.remembered+" »"));
    if(meta.reconnu){const line=el("p","meta","Reconnu par un réseau d'Atlas ("+meta.reconnu.genre+"), calculé par une formule exacte");line.title="Un petit réseau né et entraîné sur ton PC a compris quel calcul tu demandais. Le résultat vient d'une formule, pas d'une IA qui devine. Pour l'éteindre : « Créations d'Atlas »";body.append(line)}
    if(meta.auto_think)body.append(el("p","meta","Demande difficile : Atlas a réfléchi avant de répondre"));
    if(meta.files_again?.length)body.append(el("p","meta","Fichiers relus : "+meta.files_again.join(" · ")));
    if(meta.manual?.length)body.append(el("p","meta","Vérifié dans le manuel d'Atlas"));
    if(meta.corrected?.length){const p=el("p","meta",(meta.relapse?"L'erreur est revenue malgré ta correction : ":"Atlas a relu ta correction : ")+meta.corrected.map(x=>"« "+x.question+" »").join(" · ")+" ");p.append(button("Voir",()=>mistakes.open(),"quiet"));body.append(p)}
    if(meta.erreur&&meta.erreur.etat!=="question")body.append(mistakes.card(msg));
    else if(meta.misread&&!meta.online)body.append(keepRight(msg));
    if(meta.pictures?.length){
      const box=el("div","file-tiles"+(meta.pictures.length===1?" single":""));box.append(...meta.pictures.map(p=>fileTile(p.file)));body.append(box);
      const from=el("p","meta","Images trouvées par Atlas : ");
      meta.pictures.forEach((p,i)=>{if(i)from.append(" · ");if(/^https?:/.test(p.page)){const a=el("a","",p.title+" ("+p.host+")");a.href=p.page;a.target="_blank";a.rel="noopener noreferrer";from.append(a)}else from.append(p.title)});
      body.append(from);
    }
    if(meta.memory?.length)body.append(el("p","meta","Mémoire utilisée : "+meta.memory.map((x,i)=>"[M"+(i+1)+"] "+x.title).join(" · ")));
    if(meta.warnings?.length){
      const details=el("details","meta warning");details.append(el("summary","","Remarques ("+meta.warnings.length+")"));
      for(const w of meta.warnings)details.append(el("p","",w));body.append(details);
    }
    const actions=el("div","response-actions");const c=button("Copier la réponse",()=>copyText(msg.content,c));
    const memo=button("Mémoriser",async()=>{
      try{
        const title=prompt("Titre de la connaissance :",(state.chats.find(x=>x.id===state.chat)?.title||"Réponse Atlas").slice(0,150));
        if(!title)return;
        const refs=(meta.sources||[]).map(s=>s.title+" — "+s.url).join("\n");
        await api("/api/notes/add",{title,text:msg.content+(refs?"\n\nSources :\n"+refs:""),kind:"response"});
        await loadNotes();memo.textContent="Mémorisée ✓";
      }catch(e){dialogError(e)}
    });
    const seen=(meta.image||meta.vision)&&!(meta.vision_offer&&!meta.model);
    actions.append(c,seen?rememberImage(msg,body):memo);
    if(msg.content.trim()){
      const pdf=iconButton("download","Exporter en PDF",()=>working(pdf,"Création du PDF…",async()=>{
        const r=await api("/api/files/create",{name:exportName(msg)+".pdf",content:msg.content,project:currentProject()});downloadBlob(r.name,b64ToBlob(r.data))}));
      pdf.title="Télécharger cette réponse en PDF : titres, listes, tableaux et code sont mis en page";actions.append(pdf);
    }
    const folder=folderCard(msg);mendArchives(body,!!folder);if(folder)body.append(folder);
    {const sp=iconButton("volume-2","Lire",()=>speak(msg.content,sp),"speak-btn");sp.title="Lire la réponse à voix haute, sur ce PC. La voix se choisit dans « Belles voix »";actions.prepend(sp)}
    const idx=state.messages.indexOf(msg);
    if(idx===state.messages.length-1&&idx>0&&state.messages[idx-1].role==="user"&&state.messages[idx-1].id&&!state.busy){
      const rg=iconButton("refresh-cw","Régénérer",()=>regenerate(state.messages[idx-1]));rg.title="Supprimer cette réponse et en demander une nouvelle";actions.prepend(rg);
    }
    if(meta.plain&&idx===1&&state.chat>0){
      const keep=button("Garder cette réponse",async()=>{keep.disabled=true;try{await plus("routes/keep",{chat:state.chat,message:msg.id});keep.textContent="Gardée ✓"}catch(e){popError(e);keep.disabled=false}});
      keep.title="Si tu reposes exactement cette question dans une nouvelle discussion, Atlas la redonne tout de suite, pendant un mois";actions.append(keep);
    }
    if(msg.metadata?.model!=="Calculatrice locale")actions.append(button("Enseigner une correction",async()=>{
      const i=state.messages.indexOf(msg);
      await openBrain();
      $("feedback-question").value=i>0?state.messages[i-1].content:"";
      $("feedback-answer").value="";
      $("feedback-answer").focus();
    }));
    if(meta.sources?.some(x=>x.excerpt)){
      const learn=button("Apprendre les sources",async()=>{
        if(!confirm("Ajouter les extraits de ces sources web à la mémoire locale ? Vérifie leur fiabilité."))return;
        learn.disabled=true;
        try{
          let count=0;
          for(const src of meta.sources.filter(x=>x.excerpt)){
            await api("/api/notes/add",{title:src.title,text:"Source : "+src.url+"\nType : "+src.kind+"\n\n"+src.excerpt,kind:"source web"});
            count++;
          }
          await loadNotes();learn.textContent=count+" source(s) mémorisée(s) ✓";
        }catch(e){dialogError(e);learn.disabled=false}
      });
      actions.append(learn);
    }
    body.append(actions);
  }
  row.append(body);return row;
}
function renderMessages(){
  const target=$("message-list");target.replaceChildren();
  $("welcome").classList.toggle("hidden",state.messages.length>0||state.busy);
  for(const msg of state.messages)target.append(renderMessage(msg));
  if(state.busy){
    const pending=el("div","message assistant");pending.id="pending";const inner=el("div","message-inner");
    const thinkLive=el("div","thinking-live");thinkLive.id="pending-think";
    const live=el("div","message-text md");live.id="pending-text";inner.append(thinkLive);const stage=el("div","meta pending-stage","Atlas travaille…");stage.id="pending-stage";
    inner.append(live,stage);pending.append(el("div","avatar","A"),inner);target.append(pending);
  }
  $("messages").scrollTop=$("messages").scrollHeight;
}
function renderChats(){
  const list=$("chat-list");list.replaceChildren();
  for(const x of state.chats){
    const b=button("",()=>selectChat(x.id).catch(popError),"chat-entry"+(x.id===state.chat?" active":""));b.disabled=state.busy;
    const proj=x.project&&(state.projects||[]).find(p=>p.id===x.project);if(proj){const t=el("span","chat-proj",proj.name+" ·");t.prepend(icon("folder"));b.append(t)}
    b.append(document.createTextNode(x.title));b.title=x.title;list.append(b);
  }
  const cur=state.chats.find(x=>x.id===state.chat);
  const brief=state.chat<0;document.documentElement.classList.toggle("brief",brief);
  $("chat-title").textContent=brief?"Conversation éphémère":cur?.title||"Nouvelle conversation";
  $("share").disabled=state.busy||!state.messages.length;
  if(typeof renderProjectPicker==="function")renderProjectPicker(cur);
  $("delete-chat").disabled=state.busy||!state.chat;
  $("export").disabled=state.busy||!state.messages.length;
}
async function loadChats(){state.chats=await api("/api/chats");renderChats()}
async function selectChat(id){if(state.busy)return;const prev=currentProject();if(state.chat!==id&&typeof closeArtifact==="function")closeArtifact();state.chat=id;state.messages=await api("/api/messages?id="+id);renderChats();renderMessages();showNotice("");if(currentProject()&&currentProject()!==prev)applyProjectSettings(currentProject())}
function currentProject(){const c=(state.chats||[]).find(x=>x.id===state.chat);return c&&c.project?c.project:null}
async function newChat(brief=false){if(state.busy)return;const d=await api("/api/chats/new",{brief});await loadChats();await selectChat(d.id);$("prompt").focus()}
function busy(value){
  state.busy=value;$("send").disabled=value;$("new-chat").disabled=value;$("brief-chat").disabled=value;$("model").disabled=value||uncensored.on;$("freedom").disabled=value;
  $("persona").disabled=value;$("web-mode").disabled=value;
  $("send").classList.toggle("hidden",value);$("stop").classList.toggle("hidden",!value);$("stop").disabled=false;$("stop").lastChild.textContent=" Arrêter";
  clearInterval(state.liveTimer);state.liveText="";state.liveThink="";
  if(value)state.liveTimer=setInterval(pollLive,700);
  renderChats();renderMessages();
}
function thinkingBox(text,open){
  // Réflexion du modèle (v0.9.3), repliée par défaut comme dans Claude.
  const d=el("details","thinking");d.open=!!open;const sm=el("summary","",open?"Réflexion en cours…":"Réflexion ("+String(text).trim().split(/\s+/).length+" mots)");
  const body=el("div","thinking-text");body.textContent=String(text).trim();d.append(sm,body);return d;
}
function stripAttach(t){return String(t).replace(/\n\n📎 [^\n]*$/,"")}
function nearBottom(){const m=$("messages");return m.scrollHeight-m.scrollTop-m.clientHeight<160}
async function pollLive(){
  // Réponse affichée pendant qu'elle s'écrit (texte partiel lu sur le serveur).
  if(!state.busy||state.livePolling)return;state.livePolling=true;
  try{
    const r=await api("/api/chat/partial");const box=$("pending-text");
    if(box&&r.text&&r.text!==state.liveText){const stick=nearBottom();state.liveText=r.text;box.replaceChildren();state.writing=true;try{renderText(box,r.text)}finally{state.writing=false}if(stick)$("messages").scrollTop=$("messages").scrollHeight}
    if($("pending-stage")&&r.progress)$("pending-stage").textContent=r.progress;
    const pend=$("pending");
    if(pend){const cur=pend.querySelector(".approval-card");
      if(r.approval&&(!cur||cur.dataset.id!==r.approval.id)){if(cur)cur.remove();pend.querySelector(".message-inner").append(approvalCard(r.approval));const m=$("messages");m.scrollTop=m.scrollHeight}
      else if(!r.approval&&cur)cur.remove();}
    const tb=$("pending-think");
    if(tb&&r.thinking&&r.thinking!==state.liveThink){
      state.liveThink=r.thinking;let d=tb.querySelector("details");
      if(!d){d=thinkingBox("",true);tb.append(d)}
      const t=d.querySelector(".thinking-text");t.textContent=r.thinking;t.scrollTop=t.scrollHeight;
      d.querySelector("summary").textContent=r.text?"Réflexion terminée ("+r.thinking.trim().split(/\s+/).length+" mots)":"Réflexion en cours…";
    }
  }catch{}finally{state.livePolling=false}
}
async function stopGeneration(){
  if(!state.busy)return;$("stop").disabled=true;$("stop").lastChild.textContent=" Arrêt…";
  try{await api("/api/chat/stop",{})}catch(e){popError(e)}
}
async function resendFrom(userMsg,text,more){
  // Modifier / Régénérer : on supprime la question et la suite, puis on renvoie, avec les mêmes fichiers joints (v0.25.0).
  if(state.busy)return;
  try{
    await api("/api/chats/truncate",{chat:state.chat,message:userMsg.id});
    state.messages=await api("/api/messages?id="+state.chat);renderMessages();
    await sendMessage(text,userMsg.metadata?.files||[],more);
  }catch(e){popError(e)}
}
function regenerate(userMsg){resendFrom(userMsg,stripAttach(userMsg.content),{again:true})}
function editUserMessage(msg,txt,bar){
  if(state.busy)return;
  const box=el("div","edit-box");const ta=el("textarea");ta.value=stripAttach(msg.content);ta.rows=Math.min(12,ta.value.split("\n").length+1);ta.maxLength=10000;
  const ok=button("Envoyer",()=>{const v=ta.value.trim();if(v)resendFrom(msg,v)},"primary");const cancel=button("Annuler",()=>renderMessages(),"quiet");
  ta.addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();ok.click()}else if(e.key==="Escape")cancel.click()});
  const row=el("div","edit-actions");row.append(el("small","","Les réponses qui suivent seront remplacées."+(msg.metadata?.files?.length?" Les fichiers joints sont gardés.":"")),cancel,ok);box.append(ta,row);
  txt.replaceWith(box);bar.remove();ta.focus();
}
async function send(){
  if(state.busy)return;
  if(state.status?.evolution_active){showNotice("Atlas améliore actuellement son modèle neuronal. Attends la fin du cycle.");return}
  if(state.status?.studio_active){showNotice("Le Studio autonome utilise actuellement le moteur local.");return}
  const message=$("prompt").value.trim();
  if(!message){if(state.attachments.length)showNotice("Écris ce que tu veux faire de "+(state.attachments.length>1?"ces fichiers":"ce fichier")+", puis envoie.");return}
  if(state.attachments.some(f=>f.loading)){showNotice("Atlas lit encore tes fichiers : envoie ton message dans un instant.");return}
  const files=state.attachments;state.attachments=[];renderAttachments();   // un fichier glissé pendant la réponse ira au message suivant
  $("prompt").value="";
  const ok=await sendMessage(message,files);
  if(!ok){state.attachments=[...files,...state.attachments].slice(0,MAX_FILES);renderAttachments();if(!$("prompt").value)$("prompt").value=message}
}
async function sendMessage(message,joined,more={}){
  const files=joined.map(f=>f.id),names=joined.map(f=>f.name),told=joined.map(f=>f.kind==="Dossier"?f.name+" (dossier, "+f.count+" fichiers)":f.name);
  if(state.busy)return false;
  if(state.status?.evolution_active){showNotice("Atlas améliore actuellement son modèle neuronal. Attends la fin du cycle.");return false}
  if(state.status?.studio_active){showNotice("Le Studio autonome utilise actuellement le moteur local.");return false}
  if(!$("model").value&&!uncensored.on&&!message.startsWith("=")){
    showNotice("Installe d’abord un modèle local dans Diagnostics & modèles.");
    $("settings-dialog").showModal();return false;
  }
  if($("use-experts").checked&&!message.startsWith("=")&&!confirm("Envoyer cette demande aux machines de confiance inscrites ? Aucun historique ni document importé ne sera ajouté."))return false;
  const online=!uncensored.on&&isOnline($("model").value)&&!message.startsWith("=");
  if(online&&files.length&&!confirm("Envoyer aussi à l'IA en ligne le contenu de "+(files.length>1?"ces "+files.length+" fichiers":"ce fichier")+" ?\n"+told.join("\n")))return false;
  let sent=false;
  try{
    if(!state.chat)await newChat();
    const id=state.chat;const original=state.messages.slice();
    state.messages.push({role:"user",content:message+(names.length?"\n\n📎 "+names.join(", "):""),metadata:{files:joined}});
    showNotice("");busy(true);
    try{
      const data=await api("/api/chat",{chat:id,message,files,online_files:online&&files.length>0,level:uncensored.level,model:$("model").value,persona:$("persona").value,agent:$("chat-agent").value,skills_mode:$("use-skills").checked?"auto":"off",web_mode:$("web-mode").value,use_memory:$("use-memory").checked,think:$("use-think").checked,auto_think:$("use-think-auto").checked,connectors:$("use-connectors").checked,experts:$("use-experts").checked,team:$("use-team").checked,num_ctx:Number($("num-ctx").value),num_predict:Number($("num-predict").value),...more});
      state.messages.push({role:"assistant",content:data.answer,metadata:data.metadata});sent=true;
      try{if(state.chat===id)state.messages=await api("/api/messages?id="+id)}catch{}   // identifiants pour Modifier / Régénérer
      {const last=state.messages[state.messages.length-1];const a=last&&last.role==="assistant"?latestArtifactOf(last):null;if(a)setTimeout(()=>{atelier.fresh=a.content;openArtifact(a)},0)
       if(voice.auto&&last?.role==="assistant")setTimeout(()=>{const btns=[...document.querySelectorAll(".message.assistant .response-actions")];const b=btns[btns.length-1]?.querySelector(".speak-btn");speak(last.content,b)},300);voice.auto=false}
      await loadChats();loadPersonal().catch(()=>{});
    }catch(error){state.messages=original;$("prompt").value=message;popError(error)}
    finally{busy(false);$("prompt").focus()}
  }catch(e){popError(e)}
  return sent;
}
function modelList(models,online=[],preferred=""){
  const select=$("model");const key=JSON.stringify([models,online,preferred]);
  if(select.dataset.key===key)return;
  select.dataset.key=key;
  const old=select.value;select.replaceChildren();
  if(models.length){select.append(new Option(models.includes(preferred)?"Par défaut ("+preferred+")":"Automatique (matériel)","auto"));for(const m of models)select.append(new Option(m,m))}
  else select.append(new Option("Aucun modèle local",""));
  if(online.length){const g=el("optgroup");g.label="En ligne";for(const m of online)g.append(new Option(m.label+(m.provider?" · "+m.provider:""),m.name));select.append(g)}
  // Une IA en ligne disparue du menu laisse la place au modèle local, jamais à une autre IA en ligne.
  select.value=[...select.options].some(o=>o.value===old)?old:models.length?"auto":"";
  updatePrivacy();
}
/** « Tout arrêter » devient « Reprendre » tant que tout est arrêté (v0.68.0). */
function pausedNow(on){
  const b=$("stop-all");b.classList.toggle("resume",!!on);b.querySelector("span").textContent=on?"Reprendre":"Tout arrêter";b.querySelector("use").setAttribute("href",on?"#i-play":"#i-octagon-x");
  b.title=on?"Tout est arrêté. Relance ce qui était coupé, avec tes réglages de base. Extrême reste éteint":"Coupe tout ce qu'Atlas est en train de faire et rend la mémoire. Rien n'est effacé, et rien ne repart avant « Reprendre »";
}
/** Coupe tout ou relance, et renvoie la phrase à montrer. */
async function stopOrResume(){
  let text;
  try{
    if(state.status?.paused){await api("/api/resume-all",{});text="C'est reparti, avec tes réglages de base. Extrême reste éteint."}
    else{
      wantedModel.name="";
      const r=await api("/api/stop-all",{}),parts=[r.stopped.length?"Arrêté : "+r.stopped.join(", ")+".":r.left.length?"":"Atlas ne faisait rien. La mémoire est libérée."];
      if(r.left.length)parts.push("Encore en train de s'arrêter : "+r.left.join(", ")+".");
      text=[...parts,...r.notes,"Rien ne repart tout seul avant « Reprendre »."].filter(Boolean).join(" ");
    }
  }catch(e){text=e.message||String(e)}
  await refreshStatus();return text;
}
async function refreshStatus(){
  if(state.statusLoading)return;state.statusLoading=true;
  try{
    const s=await api("/api/status");state.status=s;pausedNow(s.paused);
    $("sidebar-dot").classList.toggle("on",s.connected);
    $("sidebar-status").textContent=s.connected?"Moteur local actif":"Moteur indisponible";
    $("engine-indicator").textContent=s.connected?"Connecté":"Non connecté";
    $("engine-indicator").classList.toggle("off",!s.connected);
    $("engine-message").textContent=s.message;
    $("start-engine").disabled=s.connected;
    if(!state.busy)modelList(s.models.filter(m=>!m.startsWith("huihui_ai/qwen3-abliterated:")),s.online_models,s.default_model);
    if(s.protection&&s.protection.at!==state.protected){state.protected=s.protection.at;if(Date.now()/1000-s.protection.at<600)showNotice(s.protection.text)}
    uncensoredView(s);useWhenReady(s);refreshVisionCards(s);
    const gpu=[...s.hardware.gpu,...(s.hardware.gpu_other||[])].map(g=>g.name+" · "+g.vram+" Go VRAM").join(" / ");
    $("hardware").textContent=(s.hardware.cpu||"CPU")+" · "+(s.hardware.cores||"?")+" cœurs logiques · "+(s.hardware.ram?s.hardware.ram+" Go RAM ("+s.hardware.ram_free+" Go disponibles)":"RAM non détectée")+" · "+(gpu||"aucune carte graphique dédiée détectée");
    $("auto-profile").textContent=s.auto?.model ? "Profil auto : "+s.auto.model+" · contexte "+s.auto.ctx+" · budget estimé "+s.auto.budget_gb+" Go"+(s.auto.fit?"":" · mémoire probablement insuffisante"):"Installe un modèle pour calculer le profil automatique.";
    $("cluster-count").textContent=s.cluster_count||0;
    renderMetrics(s.metrics,s.benchmark);
    $("benchmark").disabled=!s.connected||state.busy||!!s.studio_active||!!s.evolution_active||!!state.benchmarkBusy;
    $("recommended").textContent="Modèle conseillé (estimation) : "+s.hardware.recommended;
    if(!state.catalogSet){
      for(const [name,value] of Object.entries(s.catalog))$("download-model").append(new Option(name+" — "+value.label+" ("+value.size+")",name));
      $("download-model").value=s.hardware.recommended;state.catalogSet=true;
    }
    $("pull-model").disabled=s.download.active||state.busy||!!s.evolution_active;
    $("download-progress").value=s.download.progress;$("download-text").textContent=downloadText(s.download);downloadActions("download-actions",s.download);
    $("data-path").textContent=s.data_path;optionsNow();
    $("stage").textContent=s.evolution_active?"Évolution neuronale en cours…":s.progress||"Entrée pour envoyer · Maj+Entrée pour sauter une ligne · Échap pour arrêter";
    if(state.busy&&$("pending-stage"))$("pending-stage").textContent=s.progress||"Atlas travaille…";
  }catch(e){$("sidebar-status").textContent="Interface déconnectée";$("sidebar-dot").classList.remove("on")}finally{state.statusLoading=false}
}
async function loadNotes(){state.notes=await api("/api/notes");renderNotes()}
function renderNotes(){
  $("note-count").textContent=state.notes.length;$("memory-total").textContent=state.notes.length;
  const filter=$("note-filter").value.toLowerCase();
  const target=$("notes-list");target.replaceChildren();
  const notes=state.notes.filter(n=>n.title.toLowerCase().includes(filter));
  if(!notes.length)target.append(el("p","hint",filter?"Aucun résultat.":"Aucune connaissance enregistrée."));
  for(const n of notes){
    const item=el("div","note-item");const text=el("div");
    text.append(el("strong","",n.title),el("small","",n.kind+" · "+n.chars.toLocaleString("fr-FR")+" caractères"+(n.de?" · vient de "+n.de:"")+(n.off?" · éteinte":"")));
    const edit=button("Ouvrir",async()=>{if(n.kind.startsWith("ma fiche")){$("memory-dialog").close();return sheets.edit(n.id)}try{const data=await api("/api/note?id="+n.id);state.editing=n.id;$("note-heading").textContent="Modifier la connaissance";$("note-title").value=data.title;$("note-text").value=data.text;$("save-note").textContent="Enregistrer";$("cancel-edit").classList.remove("hidden");$("note-title").focus()}catch(e){dialogError(e)}});
    const del=button("Supprimer",async()=>{if(!confirm("Supprimer cette connaissance ?"))return;try{await api("/api/notes/delete",{id:n.id});if(state.editing===n.id)clearNote();await loadNotes()}catch(e){dialogError(e)}});
    item.append(text,edit,del);target.append(item);
  }
}
function clearNote(){state.editing=null;$("note-heading").textContent="Ajouter une connaissance";$("note-title").value="";$("note-text").value="";$("save-note").textContent="Mémoriser";$("cancel-edit").classList.add("hidden")}
async function saveNote(){
  try{
    const data={title:$("note-title").value,text:$("note-text").value};
    if(state.editing){data.id=state.editing;await api("/api/notes/update",data)}else await api("/api/notes/add",data);
    clearNote();await loadNotes();
  }catch(e){dialogError(e)}
}
function base64File(file){return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(",")[1]);reader.onerror=reject;reader.readAsDataURL(file)})}
// Fichier protégé (v0.34.0) : le mot de passe sert à la lecture, il n'est ni gardé ni envoyé ailleurs.
let passwordAnswer=null;
function askPassword(name,message){return new Promise(resolve=>{
  $("password-sub").textContent=name;$("password-message").textContent=message?message[0].toUpperCase()+message.slice(1):"";$("file-password").value="";
  passwordAnswer=resolve;$("password-dialog").showModal();$("file-password").focus()})}
$("password-form").addEventListener("submit",e=>{e.preventDefault();const v=$("file-password").value;if(!v)return;const done=passwordAnswer;passwordAnswer=null;$("file-password").value="";$("password-dialog").close();done?.(v)});
$("password-dialog").addEventListener("close",()=>{const done=passwordAnswer;passwordAnswer=null;$("file-password").value="";done?.(null)});
// --- v0.88.0 : tailles choisies dans « Configuration », et gros fichiers envoyés en morceaux ---
const PARCEL=16*1024*1024,sizeLimits={fichier:200,dossier:1000,nombre:10000,memoire:100};
function loadSizes(){return api("/api/tailles").then(r=>{Object.assign(sizeLimits,r.config);return r})}
/** Raison d'un refus, ou "". 0 : pas de limite fixe. */
function tooBig(size,kind){const m=sizeLimits[kind];return m&&size>m*1048576?fileSize(size)+", plus que ton réglage ("+m+" Mo). Change-le dans « Configuration », « Taille des fichiers »":""}
/** Un fichier prêt à partir : entier s'il est petit, sinon déposé morceau par morceau. */
async function parcel(file,use,say){
  if(file.size<=PARCEL)return {data:await base64File(file)||""};
  const {id}=await api("/api/files/part",{step:"start",name:file.name,size:file.size,use});
  try{for(let at=0;at<file.size;at+=PARCEL){say?.(Math.floor(100*at/file.size)+" % envoyé");await api("/api/files/part",{step:"add",id,at,data:await base64File(file.slice(at,at+PARCEL))})}}
  catch(e){dropParcel({depot:id});throw e}
  say?.("Lecture…");return {depot:id};
}
function dropParcel(p){if(p?.depot)api("/api/files/part",{step:"cancel",id:p.depot}).catch(()=>{})}
/** Envoie un fichier à une adresse d'Atlas, mot de passe demandé au besoin. */
async function sendWhole(path,body,file,use,say){
  const p=await parcel(file,use,say);
  try{return await sendFile(path,{...body,...p})}catch(e){dropParcel(p);throw e}
}
async function sendFile(path,body){
  try{return await api(path,body)}catch(e){
    for(let error=e;;){
      if(!error.password)throw error;
      const password=await askPassword(body.name,error.message.startsWith(body.name)?error.message.slice(body.name.length+3):error.message);
      if(password===null)throw Error("fichier protégé, non lu");
      try{return await api(path,{...body,password})}catch(next){error=next}
    }
  }
}
function exportName(msg){return ((state.chats.find(x=>x.id===state.chat)?.title||"Réponse Atlas").replace(/[<>:"/\\|?*\x00-\x1f]/g,"_").trim().slice(0,80).replace(/[. ]+$/,"")||"Réponse Atlas")}
function importBusy(on){for(const id of ["import-files-open","import-folder-open"])$(id).disabled=on;if(on)$("import-skipped").classList.add("hidden")}
async function importFiles(){
  const files=[...$("import-files").files];let done=0;const failures=[];importBusy(true);
  try{
    for(const f of files){try{$("import-feedback").textContent="Import de "+f.name+"…";const big=tooBig(f.size,"memoire");if(big)throw Error(big);await sendWhole("/api/notes/import",{name:f.name},f,"memoire",t=>$("import-feedback").textContent=f.name+" : "+t);done++}catch(e){failures.push(f.name+" : "+e.message)}}
    $("import-feedback").textContent=done+" fichier(s) importé(s). "+failures.join(" | ");
  }finally{$("import-files").value="";importBusy(false)}
  await loadNotes();
}
// --- Dossier entier (v0.47.0) ---
const NOT_TEXT=new Set("exe dll sys msi cab iso img bin dat lnk url pyc class jar o so obj lib pdb mp3 wav flac ogg m4a aac wma mp4 mkv avi mov wmv webm flv m4v ttf otf woff woff2 psd blend fbx uasset umap gguf safetensors pt onnx vhdx tmp bak".split(" "));
/** Trie les fichiers d'un dossier : à lire, écartés avec leur raison, et fichiers techniques passés sous silence. */
function folderPlan(files){
  const plan={read:[],skipped:[],hidden:0};
  for(const file of files){
    const path=file.webkitRelativePath||file.name,parts=path.split("/"),name=parts[parts.length-1];
    const technical=parts.slice(1).some(p=>p.startsWith(".")||/^(node_modules|__pycache__|venv|\$RECYCLE\.BIN|System Volume Information)$/i.test(p))||/^(~\$.*|thumbs\.db|desktop\.ini)$/i.test(name);
    const ext=(/\.([^.]+)$/.exec(name)?.[1]||"").toLowerCase();
    if(technical)plan.hidden++;
    else if(NOT_TEXT.has(ext))plan.skipped.push([path,"pas de texte à lire (."+ext+")"]);
    else if(!file.size)plan.skipped.push([path,"fichier vide"]);
    else if(tooBig(file.size,"memoire"))plan.skipped.push([path,tooBig(file.size,"memoire")]);
    else plan.read.push({file,path,name});
  }
  plan.read.sort((a,b)=>a.path.localeCompare(b.path,"fr",{numeric:true}));
  return plan;
}
const folderImport={stop:false};
async function importFolder(){
  const input=$("import-folder"),files=[...input.files];if(!files.length)return;
  const folder=(files[0].webkitRelativePath||"").split("/")[0]||"Dossier",{read,skipped,hidden}=folderPlan(files);
  const count={ajoute:0,modifie:0,connu:0},bar=$("import-progress"),say=t=>$("import-feedback").textContent=t;let seen=0,lost=false;
  folderImport.stop=false;importBusy(true);bar.max=read.length||1;bar.value=0;bar.classList.remove("hidden");$("import-stop").disabled=false;$("import-stop").classList.remove("hidden");
  try{
    for(const {file,path,name} of read){
      if(folderImport.stop)break;
      say("« "+folder+" » : "+(seen+1)+" sur "+read.length+". Lecture de "+name+"…");
      let p=null;
      try{p=await parcel(file,"memoire");count[(await api("/api/notes/import",{name,path,...p})).result]++}
      catch(e){
        dropParcel(p);
        if(e instanceof TypeError){lost=true;break}                 // Atlas ne répond plus : inutile d'essayer les suivants
        // Un mot de passe par fichier bloquerait tout le dossier : on le dit dans la liste.
        const why=e.password?"protégé par un mot de passe. Ajoute-le avec « Choisir des fichiers »":e.message||"fichier devenu illisible";
        skipped.push([path,why.startsWith(name+" : ")?why.slice(name.length+3):why]);
      }
      bar.value=++seen;
    }
  }finally{input.value="";bar.classList.add("hidden");$("import-stop").classList.add("hidden");importBusy(false)}
  const parts=[count.ajoute+" fichier(s) ajouté(s)"];
  if(count.modifie)parts.push(count.modifie+" modifié(s), ajouté(s) à côté de l'ancienne version");
  if(count.connu)parts.push(count.connu+" déjà en mémoire");
  if(skipped.length)parts.push(skipped.length+" non lu(s)");
  if(hidden)parts.push(hidden+" fichier(s) technique(s) ignoré(s)");
  say((lost?"Atlas ne répond plus. ":folderImport.stop&&seen<read.length?"Arrêté à "+seen+" sur "+read.length+". ":"")+"« "+folder+" » : "+parts.join(", ")+"."+(seen<read.length?" Choisis de nouveau ce dossier pour continuer.":""));
  if(skipped.length){
    const box=$("import-skipped"),shown=skipped.slice(0,300).map(([p,why])=>el("li","",p+" : "+why));
    if(skipped.length>300)shown.push(el("li","","… et "+(skipped.length-300)+" autre(s)"));
    box.querySelector("summary").textContent="Voir les fichiers non lus ("+skipped.length+")";box.querySelector("ul").replaceChildren(...shown);box.open=false;box.classList.remove("hidden");
  }
  if(!lost)await loadNotes();
}
function openMemory(){loadNotes().catch(dialogError);$("memory-dialog").showModal()}
$("new-chat").addEventListener("click",()=>newChat().catch(popError));
$("brief-chat").addEventListener("click",()=>{if(state.chat<0&&state.messages.length&&!confirm("Remplacer la conversation éphémère en cours ? Elle sera effacée."))return;newChat(true).catch(popError)});
$("settings-open").addEventListener("click",()=>{refreshStatus();loadGpu();$("settings-dialog").showModal()});
// v0.9.9 : choix de la carte graphique (NVIDIA, AMD Vulkan/ROCm, processeur) et répartition réelle GPU/CPU.
async function loadGpu(){
  try{
    const g=await api("/api/gpu");state.gpu=g;
    const sel=$("gpu-device");
    if(!state.gpuEditing){
      sel.replaceChildren(new Option("Automatique (Ollama choisit)","auto"),new Option("Processeur seul (sans carte graphique)","cpu"));
      for(const d of g.devices||[])if(d.key)sel.append(new Option(d.description+" · "+d.library+" "+d.filter_id+(d.total?" · "+d.total:""),d.key));
      if(![...sel.options].some(o=>o.value===g.config.device))sel.append(new Option(g.config.device+" (non vue au dernier démarrage)",g.config.device));
      sel.value=g.config.device;$("gpu-amd-backend").value=g.config.amd_backend;$("gpu-memory-saver").checked=!!g.config.memory_saver;
    }
    const act=(g.active||[]).map(d=>d.description+" ("+d.library+")").join(" + ");
    $("gpu-indicator").textContent=!g.running?"Moteur arrêté":act?(g.active[0].library):(g.config.device==="cpu"?"Processeur":"Aucune carte vue");
    $("gpu-indicator").classList.toggle("off",!g.running||!act);
    const loaded=(g.loaded||[]).map(m=>m.name+" : "+m.text).join(" · ");
    $("gpu-placement").textContent=(act?"Ollama utilise : "+act+". ":g.running?"Ollama n'a annoncé aucune carte graphique : le modèle tourne sur le processeur. ":"")+
      (loaded?"Modèle chargé — "+loaded:g.running?"Aucun modèle chargé pour l'instant (envoie un message pour voir la répartition GPU/processeur).":"");
    const adv=$("gpu-advice");adv.replaceChildren();
    for(const a of g.amd||[]){const p=el("p","",a.name+" ("+a.vram+" Go) — "+a.chat+" "+a.training);adv.append(p)}
    const tp={"cuda":"PyTorch CUDA (NVIDIA)","rocm":"PyTorch ROCm (AMD, Linux)","rocm-win":"PyTorch ROCm (AMD, Windows)","cpu":"PyTorch CPU"}[g.torch_profile];
    adv.append(el("p","","Entraînement neuronal : "+tp+" conseillé pour ce PC. Si tu changes de carte, Diagnostic proposera la bonne version en un clic."));
  }catch(e){$("gpu-placement").textContent=e.message}
}
["gpu-device","gpu-amd-backend","gpu-memory-saver"].forEach(id=>$(id).addEventListener("change",()=>{state.gpuEditing=true}));
$("gpu-apply").addEventListener("click",async()=>{
  $("gpu-apply").disabled=true;$("gpu-placement").textContent="Redémarrage du moteur avec le nouveau réglage…";
  try{
    await api("/api/gpu/config",{device:$("gpu-device").value,amd_backend:$("gpu-amd-backend").value,memory_saver:$("gpu-memory-saver").checked});
    state.gpuEditing=false;
    setTimeout(()=>{loadGpu();refreshStatus()},6000);
  }catch(e){dialogError(e)}finally{$("gpu-apply").disabled=false}
});
// --- Voix (v0.9.5) : dictée locale (Whisper sur ce PC) et lecture, avec une belle voix installée (v0.22.0) ou celles de Windows. ---
const voice={rec:null,chunks:[],timer:null,start:0,speaking:null,auto:false};
function speechText(md){
  return String(md).replace(/```[\s\S]*?```/g," (bloc de code) ").replace(/\$\$[\s\S]*?\$\$/g," (formule) ")
    .replace(/`([^`]+)`/g,"$1").replace(/!?\[([^\]]+)\]\([^)]+\)/g,"$1").replace(/^\s*[#>]+\s*/gm,"").replace(/^\s*[-*+]\s+/gm,"")
    .replace(/[*_~|]/g," ").replace(/\[Réponse arrêtée[^\]]*\]/g,"")
    .replace(/([^\s.!?…:;,])[ \t]*\n+/g,"$1. ").replace(/\s+/g," ").trim();   // une fin de ligne est une pause
}
// Belles voix : le texte est lu morceau par morceau. Le premier est court, pour que la lecture démarre vite.
const speech={engine:"",ctx:null,turn:0,source:null};
function speechParts(text){
  const parts=[];let part="";
  const push=()=>{if(part.trim())parts.push(part.trim());part=""};
  for(let bit of text.match(/[^.!?…]+[.!?…]*\s*/g)||[]){
    while(bit.length>400){const cut=Math.max(bit.lastIndexOf(", ",400),bit.lastIndexOf(" ",400));const at=cut>0?cut+1:400;push();parts.push(bit.slice(0,at).trim());bit=bit.slice(at)}
    if(part&&(part+bit).length>(parts.length?320:120))push();
    part+=bit;
  }
  push();return parts;
}
function speechStop(){speech.turn++;if(speech.source){try{speech.source.stop()}catch{}speech.source=null}}
async function speechSound(raw){speech.ctx=speech.ctx||new AudioContext();if(speech.ctx.state==="suspended")await speech.ctx.resume();return speech.ctx.decodeAudioData(raw)}
function speechPlay(buffer){return new Promise(ok=>{const s=speech.ctx.createBufferSource();s.buffer=buffer;s.connect(speech.ctx.destination);s.onended=ok;speech.source=s;s.start()})}
async function speechSay(text,name){
  const r=await fetch("/api/speech/say",{method:"POST",headers:{"X-Local-Token":token,"Content-Type":"application/json"},body:JSON.stringify({text,...(name?{voice:name}:{})})});
  if(!r.ok)throw Error((await r.json()).error||"Lecture impossible");
  return speechSound(await r.arrayBuffer());
}
// Lit toute la liste. Le morceau suivant se prépare pendant la lecture. Renvoie le texte non lu si la voix échoue.
async function speechRead(parts,name){
  speechStop();const turn=speech.turn;let i=0;
  const ask=n=>{const p=speechSay(parts[n],name);p.catch(()=>{});return p};
  try{
    let next=ask(0);
    for(;i<parts.length;i++){const now=await next;if(turn!==speech.turn)return null;next=i+1<parts.length?ask(i+1):null;await speechPlay(now);if(turn!==speech.turn)return null}
    return null;
  }catch(error){return turn===speech.turn?{error,left:parts.slice(i).join(" ")}:null}
}
function speakLabel(btn,text){if(btn)btn.lastChild.textContent=text}
async function speak(text,btn){
  const again=btn&&voice.speaking===btn,before=voice.speaking;
  speechStop();window.speechSynthesis?.cancel();voice.speaking=null;speakLabel(before,"Lire");if(again)return;
  const clean=speechText(text).slice(0,12000);if(!clean)return;
  if(!speech.engine)return speakWindows(clean,btn);
  voice.speaking=btn;speakLabel(btn,"Arrêter la lecture");
  const failed=await speechRead(speechParts(clean));
  if(voice.speaking!==btn)return;
  voice.speaking=null;speakLabel(btn,"Lire");
  if(failed){showNotice(failed.error.message+(window.speechSynthesis?" La suite est lue avec la voix de Windows.":""));speakWindows(failed.left,btn)}
}
function speakWindows(text,btn){
  const ss=window.speechSynthesis;if(!ss)return;
  const u=new SpeechSynthesisUtterance(text);u.lang="fr-FR";u.rate=1.02;
  const fr=ss.getVoices().filter(v=>/^fr/i.test(v.lang));const best=fr.find(v=>/natural|neural|online/i.test(v.name)&&v.localService)||fr.find(v=>v.localService)||fr[0];if(best)u.voice=best;
  u.onend=u.onerror=()=>{if(voice.speaking===btn){voice.speaking=null;speakLabel(btn,"Lire")}};
  voice.speaking=btn;speakLabel(btn,"Arrêter la lecture");ss.speak(u);
}
function micUI(on){$("mic").classList.toggle("recording",on);$("mic-time").classList.toggle("hidden",!on);$("mic").title=on?"Arrêter la dictée":"Dicter (reconnaissance vocale sur ce PC)"}
async function toggleMic(){
  if(voice.rec){voice.rec.stop();return}
  try{
    const st=await api("/api/voice");
    if(!st.available){if(confirm("La dictée vocale locale n'est pas encore installée (environ 570 Mo). Ouvrir « Vérifier & réparer » ?"))$("diag-open").click();return}
    const stream=await navigator.mediaDevices.getUserMedia({audio:true});
    const mime=["audio/webm;codecs=opus","audio/webm","audio/ogg;codecs=opus","audio/mp4"].find(m=>window.MediaRecorder&&MediaRecorder.isTypeSupported(m))||"";
    const rec=new MediaRecorder(stream,mime?{mimeType:mime}:{});voice.rec=rec;voice.chunks=[];voice.start=Date.now();
    rec.ondataavailable=e=>{if(e.data.size)voice.chunks.push(e.data)};
    rec.onstop=async()=>{
      stream.getTracks().forEach(t=>t.stop());clearInterval(voice.timer);voice.rec=null;micUI(false);
      const blob=new Blob(voice.chunks,{type:rec.mimeType||"audio/webm"});if(blob.size<800)return;
      const ext=/ogg/.test(blob.type)?"ogg":/mp4/.test(blob.type)?"m4a":"webm";
      $("mic").disabled=true;showNotice("Transcription sur ce PC… (la première fois, le modèle Whisper se télécharge)");
      try{
        const b64=await new Promise((ok,ko)=>{const r=new FileReader();r.onload=()=>ok(String(r.result).split(",")[1]);r.onerror=ko;r.readAsDataURL(blob)});
        const r=await api("/api/voice/transcribe",{data:b64,ext});
        const t=r.text.trim();if(t){const p=$("prompt");p.value=(p.value.trim()?p.value.trimEnd()+" ":"")+t;p.focus();voice.auto=true}
        showNotice(t?"":"Aucune parole reconnue.");
      }catch(e){popError(e)}finally{$("mic").disabled=false}
    };
    rec.start(1000);micUI(true);
    voice.timer=setInterval(()=>{const s=Math.round((Date.now()-voice.start)/1000);$("mic-time").textContent=Math.floor(s/60)+":"+String(s%60).padStart(2,"0");if(s>=300)rec.stop()},500);
  }catch(e){voice.rec=null;micUI(false);popError(e.name==="NotAllowedError"?Error("Micro refusé : autorise le micro pour Atlas dans les paramètres de Windows."):e)}
}
$("mic").addEventListener("click",toggleMic);
if(window.speechSynthesis)speechSynthesis.getVoices();

// --- Belles voix (v0.22.0) : Kokoro ou Qwen3-TTS, une seule installée à la fois ---
(()=>{
  const giga=n=>Number(n).toLocaleString("fr-FR",{maximumFractionDigits:1})+" Go";
  const SAMPLE="Bonjour, je suis la voix d'Atlas. Je lis tes réponses sur ce PC, sans rien envoyer sur Internet.";
  let data=null,timer=0,rec=null;
  function draw(){
    speech.engine=data.engine;const job=data.job,now=data.engines.find(e=>e.installed);
    $("speech-state").textContent=now?now.name:"Voix de Windows";$("speech-state").classList.toggle("off",!now);
    $("speech-none").classList.toggle("hidden",!!now);$("speech-active").classList.toggle("hidden",!now);
    $("speech-voice").replaceChildren(...(now?now.voices:[]).map(v=>{const o=el("option","",v.label+" : "+v.note);o.value=v.id;o.selected=v.id===data.voice;return o}));
    $("speech-remove").disabled=job.active;
    $("speech-engines").replaceChildren(...data.engines.map(e=>{
      const box=el("div","speech-engine"+(e.installed?" installed":"")),head=el("div","panel-heading");
      head.append(el("strong","",e.name),el("span","pill"+(e.installed?"":" off"),e.installed?"Installée":giga(e.gb)+" à télécharger"));
      const samples=el("div","speech-samples");
      e.voices.filter(v=>v.sample).forEach(v=>{const b=iconButton("play",v.label+", "+v.note,()=>sample(v.sample),"secondary");b.title="Écouter un extrait, sans rien installer";samples.append(b)});
      box.append(head,el("p","hint",e.summary));if(samples.children.length)box.append(samples);
      if(!e.installed){const b=button(now?"Remplacer "+now.name+" par "+e.name:"Installer "+e.name,()=>install(e,now),"primary");b.disabled=job.active;const row=el("div","button-row");row.append(b);box.append(row)}
      box.append(el("small","",e.licence));return box;
    }));
    $("speech-job").classList.toggle("hidden",!job.active);$("speech-progress").value=job.percent;$("speech-text").textContent=job.active?job.text:"";
    $("speech-result").textContent=job.active?"":job.text;
    $("speech-read").textContent=data.personal_text;
    $("speech-mine-state").textContent=data.personal?"Enregistrée":"Aucun enregistrement";$("speech-mine-state").classList.toggle("off",!data.personal);
    $("speech-forget").classList.toggle("hidden",!data.personal);
    $("speech-original").classList.toggle("hidden",!data.personal);$("speech-reference-save").classList.toggle("hidden",!data.personal);
    if(!rec&&!$("speech-reference").matches(":focus")){$("speech-fidelity").checked=!!data.fidelity;$("speech-reference").value=data.reference_text||data.personal_text}
    $("speech-reference-panel").classList.toggle("hidden",!$("speech-fidelity").checked);
    clearTimeout(timer);if(job.active)timer=setTimeout(()=>load().catch(()=>{timer=setTimeout(load,3000)}),1000);
  }
  async function load(){data=await api("/api/speech");draw()}
  const act=(path,body)=>api("/api/speech/"+path,body||{}).then(d=>{data=d;draw()}).catch(dialogError);
  async function sample(url){
    try{speechStop();window.speechSynthesis?.cancel();const turn=speech.turn;const s=await speechSound(await (await fetch(url)).arrayBuffer());if(turn===speech.turn)speechPlay(s)}catch(e){dialogError(e)}
  }
  function install(e,now){
    const text="Télécharger "+e.name+" (environ "+giga(e.gb)+") ?"+(now?"\n\n"+now.name+" sera désinstallée automatiquement, seulement quand "+e.name+" sera prête et essayée.":"")+(e.vram?"\n\nPendant une lecture, cette voix occupe environ "+giga(e.vram)+" de ta carte graphique.":"");
    if(confirm(text))act("install",{engine:e.id,confirm:true});
  }
  $("speech-open").addEventListener("click",async()=>{try{await load();$("speech-dialog").showModal()}catch(e){popError(e)}});
  $("speech-dialog").addEventListener("close",()=>{speechStop();if(rec)rec.stop()});
  $("speech-voice").addEventListener("change",()=>act("config",{voice:$("speech-voice").value}));
  $("speech-try").addEventListener("click",async()=>{
    const b=$("speech-try");b.disabled=true;b.textContent="Préparation de la voix…";
    speechStop();window.speechSynthesis?.cancel();
    try{const turn=speech.turn,sound=await speechSay(SAMPLE,$("speech-voice").value);if(turn===speech.turn)speechPlay(sound)}catch(e){dialogError(e)}
    finally{b.disabled=false;b.textContent="Écouter"}
  });
  $("speech-remove").addEventListener("click",()=>{if(confirm("Désinstaller cette voix ? Atlas lira de nouveau avec les voix de Windows."))act("remove")});
  $("speech-cancel").addEventListener("click",()=>act("cancel"));
  $("speech-fidelity").onchange=()=>{$("speech-reference-panel").classList.toggle("hidden",!$("speech-fidelity").checked);if(!$("speech-reference").value)$("speech-reference").value=data.personal_text};
  $("speech-reference-save").onclick=()=>act("reference",{fidelity:$("speech-fidelity").checked,reference_text:$("speech-reference").value});
  $("speech-original").onclick=async()=>{try{speechStop();const r=await fetch("/api/speech/original",{method:"POST",headers:{"X-Local-Token":token,"Content-Type":"application/json"},body:"{}"});if(!r.ok)throw Error((await r.json()).error);speechPlay(await speechSound(await r.arrayBuffer()))}catch(e){dialogError(e)}};
  $("speech-consent").addEventListener("change",()=>{$("speech-record").disabled=!$("speech-consent").checked});
  $("speech-forget").addEventListener("click",()=>{if(confirm("Effacer ton enregistrement de ce PC ?"))act("forget")});
  // Le moteur attend un WAV : le navigateur convertit l'enregistrement en 24 kHz, une seule piste.
  async function toWav(blob){
    const sound=await speechSound(await blob.arrayBuffer()),rate=24000,off=new OfflineAudioContext(1,Math.ceil(sound.duration*rate),rate);
    const src=off.createBufferSource();src.buffer=sound;src.connect(off.destination);src.start();
    const pcm=(await off.startRendering()).getChannelData(0),out=new DataView(new ArrayBuffer(44+pcm.length*2));
    const word=(at,t)=>[...t].forEach((c,i)=>out.setUint8(at+i,c.charCodeAt(0)));
    word(0,"RIFF");out.setUint32(4,36+pcm.length*2,true);word(8,"WAVEfmt ");out.setUint32(16,16,true);out.setUint16(20,1,true);out.setUint16(22,1,true);
    out.setUint32(24,rate,true);out.setUint32(28,rate*2,true);out.setUint16(32,2,true);out.setUint16(34,16,true);word(36,"data");out.setUint32(40,pcm.length*2,true);
    pcm.forEach((x,i)=>out.setInt16(44+i*2,Math.max(-1,Math.min(1,x))*32767,true));
    return new Blob([out],{type:"audio/wav"});
  }
  $("speech-record").addEventListener("click",async()=>{
    if(rec){rec.stop();return}
    try{
      const fidelity=$("speech-fidelity").checked,reference=$("speech-reference").value;
      const stream=await navigator.mediaDevices.getUserMedia({audio:fidelity?{echoCancellation:false,noiseSuppression:false,autoGainControl:false}:true}),chunks=[];rec=new MediaRecorder(stream);
      rec.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};
      const limit=setTimeout(()=>rec?.stop(),29000);
      rec.onstop=async()=>{
        clearTimeout(limit);stream.getTracks().forEach(t=>t.stop());const type=rec.mimeType;rec=null;$("speech-record").textContent="Enregistrer";
        try{
          const wav=await toWav(new Blob(chunks,{type}));
          const b64=await new Promise((ok,ko)=>{const r=new FileReader();r.onload=()=>ok(String(r.result).split(",")[1]);r.onerror=ko;r.readAsDataURL(wav)});
          await act("record",{data:b64,consent:$("speech-consent").checked,fidelity,reference_text:reference});
        }catch(e){dialogError(e)}
      };
      rec.start();$("speech-record").textContent="J'ai fini de lire";
    }catch(e){rec=null;dialogError(e.name==="NotAllowedError"?Error("Micro refusé : autorise le micro pour Atlas dans les paramètres de Windows."):e)}
  });
  load().catch(()=>{});
})();

// --- Connecteurs MCP (v0.9.7) ---
const POLICY_LABEL={ask:"Demander",auto:"Toujours autoriser",off:"Désactivé"};
async function loadConnectors(){
  const d=await api("/api/connectors");const on=d.servers.filter(x=>x.enabled).length;if(typeof plugins!=="undefined")plus("plugins").then(r=>{$("plugins-count").textContent=r.mine.length}).catch(()=>{});
  $("connectors-count").textContent=d.servers.length;$("use-connectors-wrap").classList.toggle("hidden",!on);
  const list=$("connectors-list");list.replaceChildren();
  if(!d.servers.length)list.append(el("p","hint","Aucun connecteur. Ajoute-en un ci-dessous."));
  for(const s of d.servers){
    const card=el("div","connector-card");const head=el("div","connector-head");
    const t=el("div");t.append(el("strong","",s.name),el("small","",s.url||s.command+" "+(s.args||[]).join(" ")));
    const tog=el("label","memory-toggle");const cb=el("input");cb.type="checkbox";cb.checked=s.enabled;tog.append(cb,document.createTextNode(" Activé"));
    cb.addEventListener("change",async()=>{try{await api("/api/connectors/update",{id:s.id,enabled:cb.checked});await loadConnectors()}catch(e){dialogError(e)}});
    const st=el("span","pill"+(s.running?" ok":""),s.running?"Démarré · "+s.tools.length+" outil(s)":s.error?"Erreur":"Arrêté");
    const test=button("Tester",async()=>{test.disabled=true;test.textContent="Démarrage…";try{const r=await api("/api/connectors/test",{id:s.id});await loadConnectors();showNotice("« "+s.name+" » répond : "+r.tools.length+" outil(s) en "+r.seconds+" s.")}catch(e){dialogError(e);await loadConnectors()}},"secondary");test.disabled=!s.enabled;
    const del=button("Supprimer",async()=>{if(!confirm("Supprimer le connecteur « "+s.name+" » ?"))return;try{await api("/api/connectors/delete",{id:s.id});await loadConnectors()}catch(e){dialogError(e)}},"secondary danger");
    head.append(t,st,tog,test,...(s.url?[loginButton(s)]:[]),del);card.append(head);
    if(s.login?.error)card.append(el("p","hint warning-text",s.login.error));
    if(s.error)card.append(el("p","hint warning-text",s.error));
    for(const tool of s.tools){
      const row=el("div","connector-tool");const tx=el("div");tx.append(el("strong","",tool.name),el("small","",tool.description));
      const sel=el("select");for(const[k,v]of Object.entries(POLICY_LABEL))sel.append(new Option(v,k));sel.value=tool.policy;
      sel.addEventListener("change",async()=>{try{await api("/api/connectors/update",{id:s.id,tool:tool.name,policy:sel.value})}catch(e){dialogError(e)}});
      row.append(tx,sel);card.append(row);
    }
    list.append(card);
  }
  const pre=$("connectors-presets");pre.replaceChildren();
  for(const p of d.presets){
    const b=el("div","preset");const tx=el("div");tx.append(el("strong","",p.name),el("small","",p.help));
    const add=button("Ajouter",async()=>{try{await api("/api/connectors/add",p);await loadConnectors()}catch(e){dialogError(e)}},"secondary");
    add.disabled=d.servers.some(x=>x.name===p.name);b.append(tx,add);pre.append(b);
  }
  return d;
}
$("connectors-open").addEventListener("click",async()=>{try{await loadConnectors();$("connectors-dialog").showModal()}catch(e){popError(e)}});
$("cn-add").addEventListener("click",async()=>{
  const env={};for(const line of $("cn-env").value.split("\n")){const m=line.match(/^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$/);if(m)env[m[1]]=m[2].trim()}
  try{await api("/api/connectors/add",{name:$("cn-name").value,command:$("cn-command").value,args:$("cn-args").value,env});["cn-name","cn-command","cn-args","cn-env"].forEach(i=>$(i).value="");$("cn-feedback").textContent="Ajouté ✓ : clique sur Tester.";await loadConnectors()}catch(e){dialogError(e)}
});
loadConnectors().catch(()=>{});
function approvalCard(ap){
  const card=el("div","approval-card");card.dataset.id=ap.id;
  card.append(el("strong","","Atlas veut utiliser « "+ap.label+" »"),el("pre","",JSON.stringify(ap.arguments||{},null,2).slice(0,3000)));
  const row=el("div","approval-actions");
  const send=(allow,always)=>async()=>{row.querySelectorAll("button").forEach(b=>b.disabled=true);try{await api("/api/chat/approve",{id:ap.id,allow,always})}catch(e){popError(e)}};
  row.append(button("Refuser",send(false,false),"secondary"),...(ap.once?[]:[button("Toujours autoriser cet outil",send(true,true),"secondary")]),button("Autoriser une fois",send(true,false),"primary"));
  card.append(row);return card;
}
function toolsBox(tools){
  const d=el("details","meta tools-used");d.append(el("summary","","Outils utilisés ("+tools.length+")"));
  for(const t of tools){const p=el("div","tool-entry");p.append(el("strong","",(t.refused?"✗ ":t.error?"⚠ ":"✓ ")+t.label),el("pre","",JSON.stringify(t.arguments||{})+"\n→ "+(t.result||"")));d.append(p)}
  return d;
}

// --- IA en ligne (v0.11.0) ---
const online={data:null};
async function loadOnline(){online.data=await api("/api/online");renderOnline()}
async function onlineSave(path,data){
  $("online-feedback").textContent="";
  try{await api(path,data);await loadOnline();await refreshStatus();return true}catch(e){dialogError(e);await loadOnline().catch(()=>{});return false}
}
// v0.12.0 : bulles « i ». Le texte s'ouvre sous l'élément, au clic, à la souris comme au doigt.
const INFOS={
  evoprogres:"Un score est la part de bonnes réponses à un examen dont les questions ne servent jamais à apprendre. Le score de départ est celui du premier réseau de cette matière. Un changement n'est gardé que si l'examen ne baisse pas. Atlas les agrandit et les relie entre eux en priorité. Ils travaillent à côté de l'IA qui te parle : ils ne la rendent pas plus savante. « Tes questions : reconnaître le calcul demandé » sert directement dans le chat.",
  evocomprehension:"Atlas compte les fois où tu lui dis que sa réponse n'allait pas : « non », « ce n'est pas ce que je demande », « tu n'as pas compris ». Il ne garde que des nombres, jamais tes phrases. Si la part baisse au fil des semaines, il te comprend mieux.",
  evopaliers:"Atlas mesure le matériel et refait ce tableau quand il change. Rien ne dépend d'une liste de cartes. Pour entraîner une IA plus grande que la carte, il lit son fichier morceau par morceau depuis le disque : seule la durée augmente.",
  importer:"Atlas lit le texte de tes documents et le garde sur ce PC, pour toutes tes conversations : PDF (même scannés), Word, Excel, PowerPoint, LibreOffice, EPUB, e-mails, bases de données, texte, code, archives et même un format inconnu, dont il garde les textes lisibles. Chaque texte est gardé en entier. La taille acceptée se règle dans « Configuration », « Taille des fichiers ». Un fichier protégé demande son mot de passe, qui n'est pas gardé. Le texte lu, lui, est gardé en clair. « Choisir un dossier » prend tous les fichiers lisibles, sous-dossiers compris, et rien ne quitte ton PC. Un fichier déjà en mémoire n'est pas ajouté deux fois. À la fin, Atlas liste ceux qu'il n'a pas pu lire.",
  motdepasse:"Le mot de passe sert à ouvrir ce fichier une fois, sur ce PC. Atlas ne le garde pas et ne l'envoie nulle part. Le texte lu est gardé avec la conversation, comme pour tout fichier joint.",
  mesfichiers:"Le dossier où Atlas range ce qu'il crée : PDF, Word, Excel, PowerPoint, LibreOffice, RTF, EPUB, archives, code. Demande par exemple « Fais-moi un PDF de ce résumé », puis appuie sur « Enregistrer dans Mes fichiers ». Coche plusieurs fichiers pour les télécharger ensemble, tels quels ou dans une seule archive. Pour donner un dossier à lire à Atlas, utilise plutôt « Joindre un dossier », à côté du trombone.",
  rangement:"La place prise par chaque sorte de fichier et le disque où elle se trouve. Les conversations et les souvenirs restent sur ce PC : une base ouverte sur un NAS s'abîme à la moindre coupure. Tu peux en faire une sauvegarde automatique plus bas.",
  deplacer:"Atlas copie tes IA, vérifie chaque fichier par son empreinte, change de dossier, puis contrôle que le moteur les retrouve toutes. Sinon il garde l'ancien dossier. L'ancienne copie reste là jusqu'à ce que tu l'effaces. Préfère un SSD : une IA rangée sur un disque dur ou un NAS met longtemps à se charger. Si tu utilises aussi Ollama en dehors d'Atlas, il continuera à chercher ses IA dans l'ancien dossier.",
  copierapide:"Pour une IA du second moteur rangée sur un NAS ou un disque externe : Atlas en garde une copie sur ce PC. Elle se charge plus vite et marche même si l'autre disque est débranché.",
  fluidite:"La carte graphique qui fait tourner ton IA affiche aussi ton écran. Quand Atlas lit un site ou apprend pendant des heures, la barre des tâches et le menu Démarrer peuvent se bloquer. Avec « Attendre », ces tâches de fond s'arrêtent dès que tu touches la souris ou le clavier, ou qu'un jeu ou un film est en plein écran. Elles reprennent après 2 minutes de calme. Le chat, l'agent et ce que tu viens de lancer toi-même n'attendent pas, sauf « Apprendre un site », qui dure des heures.",
  configuration:"Ici, tu règles d'un seul endroit ce qu'Atlas peut prendre sur ce PC. Les curseurs changent aussi les limites de l'intelligence évolutive, du Mini-datacenter et de « Cluster intelligent », et un changement fait là-bas se voit ici. Tout s'applique aussitôt. La protection contre la chaleur reste active dans tous les cas.",
  puissance:"« Automatique » ne limite rien : chaque écran garde ses réglages. Un profil ou un curseur pose une limite dans tout Atlas. Pour le processeur, Atlas fait travailler moins de cœurs. Une carte graphique ne se bride pas : Atlas se repose entre deux calculs de fond pour respecter la part choisie en moyenne, donc sa charge monte et descend. Le chat n'attend jamais ce repos, mais il écrit moins vite si l'IA tourne sur un processeur limité. La mémoire vaut pour l'intelligence évolutive et « Cluster intelligent » : elle ne change pas la taille de l'IA du chat.",
  apprentissagepc:"« Seulement quand je n'utilise pas le PC » : l'apprentissage s'arrête dès que tu touches la souris ou le clavier, ou qu'un film ou un jeu est en plein écran. Il reprend après 2 minutes de calme. « Intensité » : à 100 %, il enchaîne ; à 50 %, il se repose aussi longtemps qu'il travaille. Tu retrouves ces deux réglages dans « Configuration », « Apprentissage web » et « Apprendre un site » : ce sont les mêmes.",
  extreme:"L'apprentissage web et « Apprendre un site » travaillent sans pause : ils n'attendent plus que tu quittes le PC, ignorent leur intensité, leurs heures et la limite de la carte graphique, et les recherches s'enchaînent. Windows peut ramer, le PC chauffe et consomme davantage. Tes questions passent toujours en premier. La limite du processeur, la protection contre la chaleur et le respect des sites (pauses, pages interdites) restent actifs. Extrême reste allumé, même après un redémarrage, jusqu'à ce que tu le coupes ou que tu appuies sur « Tout arrêter ».",
  horairepuissance:"Entre ces deux heures, Atlas prend ce profil à la place de tes réglages. Par exemple « Puissant » de 22 h à 7 h. Ensuite, tes réglages reviennent tout seuls. Atlas doit être ouvert et le PC allumé.",
  encemoment:"Ce qui travaille dans Atlas à cet instant, et la charge de tout le PC, autres programmes compris. « Tout arrêter » coupe aussi Extrême, l'intelligence évolutive et le prêt de ce PC. Rien ne repart tout seul avant « Reprendre », même si tu fermes Atlas : ni apprentissage, ni tâche programmée. Le chat répond toujours et les simples rappels sonnent.",
  protection:"Pendant qu'Atlas travaille, il lit la température et la mémoire toutes les 5 secondes. Quand la mémoire vive manque, il met d'abord en pause son travail de fond, retire l'IA de la mémoire, puis reprend tout seul. Si cela ne suffit pas, si cela arrive plus de trois fois en une heure ou si une température est trop haute, il fait la même chose que « Tout arrêter » et te dit pourquoi. « Non lisible » : ton PC ne donne pas cette température aux programmes, Atlas ne peut donc pas la surveiller. Windows ne donne jamais celle du processeur.",
  routeur:"Atlas reconnaît le sujet de ta demande avec des mots-clés, puis choisit l'IA installée la mieux placée. Rien n'est envoyé sur Internet. Cela ne sert que si le menu « Modèle » du chat est sur « Automatique ». Changer d'IA prend quelques secondes, le temps de la charger.",
  sujets:"Laisse « Atlas choisit », ou donne toi-même une IA à un sujet. L'estimation d'Atlas vient de la taille et de la spécialité de l'IA, pas d'un examen : « Comparer deux IA », dans « Mes IA installées », te donne une vraie réponse. Les IA sans refus ne sont jamais proposées ici.",
  theme:"Choisis les couleurs d'Atlas. Chaque carte montre celles de son thème : cinq clairs et six sombres. « Comme Windows » garde les couleurs classiques et suit le réglage de ton PC, même s'il change le soir. Atlas Neural Live suit ton choix, même dans sa fenêtre séparée. La fenêtre de démarrage et la page du téléphone le suivent à leur prochaine ouverture.",
  telechargements:"Chaque bouton « Télécharger » d'Atlas suit ces choix. « Compressé » réunit et réduit les fichiers : 7z par défaut, ZIP, ou RAR si WinRAR est installé. Le dossier de départ est Téléchargements. Un fichier déjà présent n'est jamais remplacé : le nouveau s'appelle « nom (2) ».",
  optionschat:"« Options » montre les réglages du message : l'IA, Internet, la réflexion, la mémoire, le niveau, le mode, le style, l'agent et les autres. Choisis, puis clique dans ton message : elles se recachent et laissent plus de place à la discussion. Tes choix restent actifs. À côté du bouton, Atlas écrit l'IA choisie et ce que tu as changé.",
  modeexpert:"Atlas range ses outils avancés pour garder un écran simple. Coche cette case pour les voir tout le temps. Décochée, ils restent à un clic : « Plus d'outils » dans le menu et « Réglages avancés » dans les fenêtres. Les options du message ont leur propre bouton, « Options ». Aucune fonction n'est retirée.",
  comparer:"Atlas pose la même question à deux IA installées, l'une après l'autre, et affiche les deux réponses avec leur vitesse. La seconde attend que la première soit sortie de la mémoire. Rien n'est ajouté à tes conversations.",
  toutinstaller:"Un seul accord prépare ton PC : Atlas télécharge et installe chaque logiciel coché, l'un après l'autre, y compris l'IA qui regarde les images. S'il manque de la place ou de la mémoire, elle est ignorée et la liste dit pourquoi. Sans winget, il prend l'installateur officiel et vérifie sa signature. Restent à toi : les fenêtres d'autorisation de Windows (KiCad, Tailscale, WSL et Docker), le contrat de Docker à son premier lancement et la connexion à ton compte Tailscale. Chaque « i » de la liste ouvre la fiche du logiciel.",
  conscience:"Demande-lui « Que fais-tu en ce moment ? », « Qu'as-tu fait aujourd'hui ? » ou « Pourquoi ça n'avance pas ? » : Atlas lit son état réel et répond sans deviner. Il garde un journal : noms des travaux, durées, nombres et motif d'un échec. Avec lui, il entraîne ses propres petits réseaux pour prévoir une durée ou un blocage. Une prévision est toujours annoncée comme une estimation. Tout reste sur ce PC.",
  prevenir:"Atlas t'avertit seulement si un appareil part en plein travail, si un travail échoue ou ne bouge plus, ou s'il vient de réparer quelque chose. Au plus 4 avis par heure, et jamais deux fois le même en 30 minutes.",
  reparer:"Atlas relance son moteur, refait une étape qui ne bouge plus, recharge l'IA, relance la relecture ou reprend un téléchargement. Il commence par ce qui a déjà marché ici, vérifie le résultat, s'arrête après trois essais et te dit ce qu'il a fait. Il ne change aucun réglage, n'efface rien et ne fait rien après « Tout arrêter ».",
  journaux:"Quatre journaux. « Erreurs et bugs » : ce qui a raté. « Évolution » : ce qu'Atlas a appris ou créé. « Activité » : ses travaux et ses actions sur tes fichiers. « Discussions » : comment chaque réponse a été faite, avec les sites consultés. Tout reste sur ce PC. Les clés et les mots de passe reconnus sont masqués.",
  journauxjour:"Le résumé de la journée, depuis minuit. « À regarder » montre seulement les erreurs vues depuis moins de 24 heures et pas encore réglées. Une vieille erreur reste dans le journal avec l'étiquette « Ancienne » : elle ne revient pas ici.",
  journauxduree:"Chaque jour, Atlas enlève les lignes plus anciennes que cette durée. Cela vaut aussi pour le journal des travaux et le journal des actions. Tes discussions, tes fiches et ce qu'il a appris ne sont jamais effacés par ce nettoyage.",
  activite:"Chaque ligne donne l'heure, le type et ce qui se passe : modèle chargé ou retiré de la mémoire, mémoire du PC et de la carte graphique, question traitée, souvenir enregistré, apprentissage, téléchargement, erreur. Le texte de tes conversations et de tes souvenirs n'y est jamais écrit, et les clés sont masquées. Remonte dans la liste pour arrêter le défilement.",
  fenetrenoire:"C'est la même liste, dans une fenêtre à part. Tu peux la fermer à tout moment : Atlas continue de marcher. Décoche la case si tu ne veux plus la voir au démarrage.",
  reprendre:"À la désinstallation, « Exporter puis retirer » copie tes données dans un dossier « Atlas-export ». Ici, Atlas le relit : il vérifie que chaque fichier est intact, puis ajoute discussions, souvenirs, projets, apprentissage, skills et réglages au prochain démarrage. Rien n'est effacé : un fichier différent déjà présent est d'abord copié dans _backups, et une clé déjà renseignée est gardée.",
  panneaucode:"Le code de la discussion s'ouvre ici en grand, avec ses numéros de ligne. Le menu du haut passe d'un bloc à l'autre et d'une version à l'autre. « Exécuter » lance le programme dans un bac à sable, sans Internet ni accès à tes fichiers : il lui faut Docker. Une page web, un dessin SVG ou un schéma s'affiche aussi en vrai, avec « Aperçu ». Échap ferme le panneau.",
  miseajour:"Atlas vérifie chaque nouvelle version avant de la garder. Problème grave : il remet l'ancienne tout seul. Petit défaut : il garde la nouvelle et te dit quelle fonction est concernée. Tes conversations et tes réglages ne sont jamais touchés. Plus de détails : « Manuel », fiche « Mettre Atlas à jour ».",
  // v0.25.0 : images jointes.
  retenirimage:"Atlas garde le texte que tu valides, pas l'image. Il s'en sert ensuite pour répondre à tes questions, avec toutes tes IA locales, sans que tu remettes la photo. Une IA peut mal lire une image : sans ce clic, Atlas ne retient rien de sa réponse. Ce que tu écris toi-même alimente tes souvenirs comme avant. Le texte reste sur ton PC et se supprime dans « Mémoire locale ».",
  vision:"Une IA de texte lit et écrit, mais ne voit pas. Pour regarder une image, Atlas a besoin d'une deuxième IA, dite « de vision ». Il la prend seulement quand tu joins une image, puis revient à ton IA habituelle. Tout se passe sur ton PC : l'image ne part pas sur Internet. La taille proposée dépend de ta carte graphique et de ta mémoire. « Tout installer » l'installe aussi ; une fois en place, Atlas regarde chaque image sans rien te demander. Tu peux la supprimer quand tu veux dans « Mes IA installées ».",
  // v0.22.0 : niveaux du chat.
  noncensure:"Normal : le modèle choisi répond, avec ses refus habituels. Non censuré : un modèle local dont on a retiré les refus aborde presque tous les sujets sans faire la morale, et signale encore un danger réel. Extrême : le même modèle, sans avertissement ni détour, y compris sur des sujets crus ou sombres ; Atlas te demande de confirmer. Aux deux derniers niveaux, il se trompe davantage : vérifie. À tous les niveaux, il a pour consigne de refuser d'aider à causer un tort grave à quelqu'un et tout contenu sexuel impliquant un mineur. Atlas choisit la taille du modèle selon ce PC et revient à « Normal » quand tu le fermes.",
  enligne:"Atlas répond normalement avec l'IA installée sur ton PC. Ici, tu peux aussi lui faire utiliser des IA plus puissantes, installées sur les ordinateurs d'autres organisations et accessibles par Internet.",
  activation:"C'est l'interrupteur général. Coché : tu peux choisir une IA en ligne dans le chat. Décoché : rien ne part sur Internet vers ces IA, même si des hébergeurs sont prêts.",
  hebergeurs:"Un hébergeur prête ses ordinateurs pour faire fonctionner de grandes IA. Une même IA, par exemple DeepSeek, peut être proposée par plusieurs hébergeurs. En activer plusieurs te donne plus de réponses gratuites par jour. Tu n'es pas obligé de tous les utiliser.",
  cle:"Une clé est un long code qui dit à l'hébergeur que la demande vient de ton compte. Pour l'obtenir : appuie sur « Créer une clé », inscris-toi gratuitement, copie le code, puis colle-le ici. Elle reste sur ton PC, dans le fichier .env. Ne la donne à personne et ne la colle pas dans une conversation.",
  quota:"C'est la quantité gratuite accordée par l'hébergeur, par exemple 100 demandes par jour. Une fois atteinte, il faut attendre. Un « token » est un petit morceau de texte : 1 000 tokens font environ 700 mots.",
  routeurligne:"Le routeur est l'aiguilleur d'Atlas. Il regarde ta demande (code, réflexion, question courte), choisit une IA cochée qui convient, et passe à une autre si elle est épuisée ou en panne. Si aucune ne répond, ton IA locale prend le relais. Décoche une IA pour qu'il ne l'utilise jamais.",
  lecons:"Quand une IA en ligne te répond, Atlas garde la question et la réponse sur ton PC. Il peut les relire plus tard pour mieux t'aider, même sans Internet. Tu peux lire ou supprimer chaque leçon.",
  entrainement:"L'entraînement modifie l'IA locale pour qu'elle retienne des leçons. Seules servent les réponses dont l'autorisation est établie, et qui ne viennent ni d'une page web, ni d'un fichier, ni d'une suite de conversation. Les autres restent consultables dans la mémoire.",
  // v0.22.0 : page « Mes IA installées ».
  iainstallees:"Chaque IA garde sa place sur le disque, même quand elle ne sert pas. Une seule remplit en général la mémoire à la fois : celle qui répond. En garder plusieurs ne ralentit donc pas ton PC. La poubelle rouge supprime une IA, après une question. Tu pourras toujours la télécharger de nouveau. « Tester » pose une petite question à l'IA et mesure sa vitesse. Chaque PC garde ses propres IA : sur un nouveau PC, installe-les de nouveau.",
  moteuria:"Le moteur est le programme qui fait tourner les IA sur ton PC. Atlas le contrôle ici pour de vrai : il lui parle, vérifie son dossier, la connexion à Internet et ses dernières erreurs. « Réparer automatiquement » installe ce qui manque, relance le moteur s'il ne répond plus et reprend un téléchargement interrompu. Tes IA et tes conversations ne sont pas touchées.",
  // v0.28.0 : catalogue ouvert, mises à jour et fichiers d'origine.
  meilleureia:"Atlas regarde ta carte graphique et ta mémoire, puis choisit une seule IA dans sa sélection. Économique : petite IA, mémoire vite libérée. Équilibré : bonne IA, en laissant de la place à tes programmes. Performance maximale : la plus grande qui tient sur ta carte. Le mode change aussi la mémoire qu'Atlas utilise pendant ses réponses.",
  selectionia:"Une courte liste d'IA choisies pour Atlas. Elle est relue sur Internet : une nouvelle IA peut y arriver sans mettre Atlas à jour. Point vert : elle tient sur ta carte graphique. Orange : elle marche, mais lentement. Rouge : impossible sur ce PC.",
  chercheria:"Hugging Face est le site où les éditeurs publient leurs IA. « Versions » montre plusieurs tailles de la même IA : plus elle est compressée, plus elle est légère, et plus elle se trompe. Atlas t'indique celle qui convient. Il ne télécharge que des poids, jamais un programme.",
  majia:"Atlas compare tes IA à celles publiées par leur éditeur. Il signale une nouvelle version, ou une IA plus récente de sa sélection. Rien ne s'installe sans ton clic. Pendant une mise à jour, l'ancienne version est gardée, et Atlas la remet si la nouvelle ne répond pas.",
  secondmoteur:"Une IA que tu as déjà téléchargée, par exemple avec LM Studio, ou rangée sur un autre disque ou un NAS. Colle le chemin de son fichier .gguf : Atlas l'utilise là où il est, sans le copier ni le déplacer. Si l'IA est en plusieurs morceaux, colle le chemin du premier. Atlas la fait tourner avec llama.cpp, son second moteur, qu'il installe tout seul.",
  originaux:"C'est aussi le dossier des IA du second moteur. Ollama garde les IA sous des noms illisibles. Atlas peut aussi les ranger sous leur vrai nom, au format GGUF publié par l'éditeur. Sur le même disque, c'est le même fichier avec un second nom : aucune place en plus. Sur un autre disque, c'est une copie vérifiée. Ne modifie pas ces fichiers : Atlas s'en sert.",
  iainstaller:"La disquette télécharge l'IA, puis lui pose une vraie question. Si elle répond, Atlas la choisit pour le chat. Tu peux annuler à tout moment. Si Atlas se ferme ou si la connexion coupe, le téléchargement reprend là où il en était. Seules les IA qui tiennent dans ta mémoire et sur ton disque sont affichées. Les autres IA installées restent en place.",
  // v0.13.0 : page « Direction d'Atlas ».
  direction:"C'est ici que tu diriges ton IA. Atlas relit ce texte avant chaque réponse de l'IA locale, dans le Studio et quand il crée une compétence. Il s'en sert aussi comme exemples si tu lances un entraînement. Un petit modèle peut parfois oublier une règle.",
  mission:"En une ou deux phrases, ce que ton IA doit devenir et pour quoi tu veux l'utiliser.",
  objectifs:"Ce que ton IA doit savoir faire. Le premier est le plus important : utilise la flèche pour changer l'ordre. Un objectif « Atteint » n'est plus envoyé au modèle. Pour l'instant, c'est toi qui changes l'état ; les examens automatiques viendront plus tard.",
  regles:"Une règle « Toujours » ou « Jamais » par ligne, courte et précise. Décoche une règle pour la suspendre sans la perdre. Peu de règles claires marchent mieux qu'une longue liste.",
  caractere:"La façon de parler de ton IA. Si tu choisis un style dans le chat, il passe avant pour cette réponse.",
  skillsagents:"Un skill est une méthode écrite : Atlas la suit quand ta demande s'y prête. Un agent est un spécialiste, avec son rôle, ses skills, son IA et ses droits. Tu le choisis dans la discussion, dans « Confier un travail » ou dans une tâche programmée. Ce sont des textes : ils guident ton IA, ils ne la rendent pas plus savante.",
  skillstous:"Ces boutons agissent sur toute la liste affichée, pages suivantes comprises : les skills ou les agents, selon l'onglet, et seulement les résultats si tu as cherché ou filtré. Allumer une fiche permet à Atlas de la choisir ; il n'en prend que quelques-unes par message. Atlas te demande avant d'allumer des fiches importées. « Annuler » remet chaque fiche comme avant.",
  skillsrelire:"Ton IA locale lit chaque fiche de la liste affichée, pages suivantes comprises, et donne un avis : conseillée, à vérifier ou déconseillée, avec la raison. L'état et la barre s'affichent ici, en haut du chat et dans la fenêtre noire. Rien n'est allumé, éteint ni modifié sans toi. Le chat passe avant, et la relecture respecte « Configuration » et la protection du PC. Tu peux la mettre en pause ou fermer Atlas : elle reprend où elle en était. C'est un premier tri : une IA peut se tromper, surtout une petite.",
  skillsindex:"« Indexer » fait lire chaque fiche par une petite IA locale qui compare le sens des textes. Atlas trouve alors une fiche en anglais pour une demande en français, même sans mot commun. Le chat passe toujours avant. Tes avis, « Bon choix » et « Mauvais choix », comptent aussitôt pour les demandes proches. Quand il y en a assez, un petit réseau de neurones s'entraîne dessus, et ne sert que s'il fait mieux à un examen. Atlas garde les mots utiles de ta demande, sur ce PC, jamais ceux d'une discussion éphémère.",
  creerdemande:"Décris-le en une phrase. Ton IA locale écrit la fiche, sans rien envoyer sur Internet. Lis-la, puis clique sur « Ajouter à Atlas » : elle est rangée et active tout de suite. Un agent créé ainsi peut lire et chercher, mais pas modifier tes fichiers ni agir sur ton PC. Tu lui ouvres ces droits avec « Modifier ».",
  creerfichier:"Une fiche au format des skills et agents publics, par exemple SKILL.md, ou une archive .zip. Elle arrive éteinte : lis-la, puis coche-la dans la liste. Les programmes contenus dans une archive ne sont jamais copiés.",
  creerfiche:"Pars d'un modèle et change ce qui ne te convient pas. La phrase « Ce qu'il fait, et quand l'utiliser » compte le plus : c'est elle qu'Atlas lit pour choisir la bonne fiche. « Essayer » pose ta demande à ton IA avec cette fiche, sans rien enregistrer.",
  creerdroits:"C'est un plafond. Quand tu lui confies un travail, tu coches encore ce que tu permets cette fois : une case absente ici reste interdite. Un agent ne peut jamais s'ajouter un droit. Dans la discussion, ces droits ne servent pas.",
  autonomie:"Une compétence (skill) est une fiche de méthode qu'Atlas écrit pour mieux réussir un type de demande. Ici, tu choisis s'il peut activer sans toi celles qu'il invente de lui-même. Ce que tu lui demandes s'ajoute toujours d'un clic, par toi. C'est le même réglage que dans « Skills & agents ».",
  directionenligne:"Décoché : ta direction reste sur ton PC et seule l'IA locale la suit. Coché : son texte part aussi vers l'hébergeur en ligne que tu utilises. N'y mets alors rien de personnel.",
  essayer:"Atlas pose ta question deux fois à l'IA locale : sans ta direction, puis avec. Tu vois ce qu'elle change, même avant d'enregistrer.",
  historique:"Chaque enregistrement est gardé. « Revenir » remet une ancienne version en service, et l'actuelle reste dans la liste.",
  // v0.14.0 : explorateur web.
  professeur:"Atlas écrit une question sur un de tes sujets, essaie d'y répondre seul, puis pose la même question à deux IA en ligne différentes. Ce qui part en ligne : la question et, pour un exercice de code, le code proposé et le résultat de ses tests. La question est écrite à partir de ton objectif, donc le thème de l'objectif peut se deviner. Tes souvenirs, notes, conversations et fichiers ne sont pas envoyés.",
  profseance:"« Commencer » lance une séance tout de suite. Sans sujet, Atlas prend le prochain objectif de ta page « Direction d'Atlas ». Une séance peut durer plusieurs minutes, car ton IA locale travaille aussi. Si tu écris dans le chat, tu passes avant.",
  proftrancher:"Ici les réponses ne sont pas confirmées : les deux IA ne sont pas d'accord, une seule a répondu, ou le code a échoué aux tests. Rien n'est appris tant que tu n'as pas choisi. Tu peux garder une réponse, écrire la tienne ou écarter la question.",
  profprogres:"Sur les 20 derniers exercices corrigés de chaque sujet, le nombre que ton IA locale a réussi seule, avant de voir la correction. C'est un repère : les questions changent à chaque fois.",
  profreglages:"Atlas doit être ouvert pour travailler. Chaque exercice utilise en général deux à trois appels gratuits aux IA en ligne, et les limites de la page « IA en ligne » restent valables. Mets la même heure de début et de fin pour ne pas limiter les horaires.",
  profcahier:"Tous les exercices faits. « Déjà su » : ton IA locale avait bon, rien à apprendre. « Appris » : la correction est devenue une leçon, relue avant de répondre à une question proche. « Gardé pour l'examen » : environ une question sur quatre n'est pas apprise et sert à mesurer les progrès. Quand l'hébergeur le permet, la leçon peut aussi servir à l'entraînement. Deux IA peuvent se tromper ensemble : tu peux retirer une leçon dans « IA en ligne ».",
  erreurs:"Quand tu corriges Atlas dans la discussion, par exemple « non, c'est 3,3 V, pas 5 V », il en tire une fiche et un exercice. La fiche est relue quand la même question revient. L'exercice repose la question à ton IA de temps en temps. Tout reste sur ce PC, et tu peux tout modifier ou oublier.",
  erreursexercices:"Atlas repose chaque question à ton IA : d'abord sans la fiche, puis avec si elle s'est trompée. Un exercice réussi revient après 1, 3, 7, 21, 60 puis 120 jours. Un exercice raté revient le lendemain. Un nombre est comparé par Atlas. Une phrase peut être comparée par ton IA : c'est alors une estimation.",
  examen:"Un élève qui connaît le corrigé par cœur ne prouve rien. Ici, les questions ne servent jamais à l'entraînement : une bonne note montre donc un vrai progrès. Tout se passe sur ton PC, rien ne part en ligne.",
  exampasser:"Ton IA locale répond à chaque question sans ta mémoire ni tes leçons, pour mesurer le modèle seul. Un examen peut durer longtemps sur un petit PC. Si tu écris dans le chat, tu passes avant. Conseil : passe un examen avant ton prochain entraînement, puis un autre après.",
  examcomparer:"Atlas compare la version actuelle à la version précédente, seulement sur les questions posées aux deux. Avec peu de questions, un écart peut venir du hasard : Atlas te le dit. Les réponses rédigées sont corrigées par ton IA locale elle-même, donc c'est une estimation. Les nombres et le code sont contrôlés par Atlas.",
  examreglages:"Coché, Atlas passe un examen dès qu'une nouvelle version du modèle est en service, dans les horaires choisis et quand Atlas est ouvert. Mets la même heure de début et de fin pour ne pas limiter les horaires.",
  examquestions:"Il y a toujours 8 questions de base. Le mode Professeur garde aussi environ une question confirmée sur quatre pour l'examen, au lieu de l'apprendre. Tu peux ajouter les tiennes : si la réponse est un nombre, écris seulement le nombre. Pour mesurer un objectif, choisis son texte comme sujet.",
  tableau:"Pour savoir si Atlas progresse vraiment, il faut lui reposer les mêmes questions à chaque version, et les poser aussi à d'autres IA. La correction est faite par une règle, jamais par une IA. Ces 40 questions ne sont jamais apprises. Elles ne mesurent pas tout : ni le style, ni les longues discussions, ni les images, ni un vrai programme.",
  tableaunotes:"La note est le nombre de bonnes réponses sur 40. « Erreurs » compte les réponses fausses données avec assurance : une IA qui dit « je ne sais pas » se trompe moins. « Écart » compare chaque IA à Atlas : avec 40 questions, deux ou trois points d'écart peuvent venir du hasard. Le temps est celui d'une question typique. « Réponses collées » : l'IA a reçu les 40 questions d'un coup, ce qui n'est pas tout à fait la même épreuve.",
  tableauversions:"Une ligne par version d'Atlas, avec sa dernière note. Si l'IA utilisée a changé entre deux versions, le progrès vient peut-être d'elle et non d'Atlas : compare avec la note de cette IA seule dans le classement.",
  tableaupasser:"Atlas répond comme dans la discussion, mais sans ta mémoire, sans Internet et sans connecteur. Une IA installée répond seule, sans l'aide d'Atlas : la différence montre ce qu'Atlas apporte. Une IA en ligne reçoit les questions par Internet et utilise ton quota gratuit ; rien de personnel ne part. Compte de quelques minutes à plus d'une heure par IA. Si tu écris dans le chat, tu passes avant. Une série arrêtée reprend où elle en était pendant 7 jours.",
  tableaucoller:"Atlas ne peut pas interroger ChatGPT ou Claude à ta place sans abonnement payant. Copie les questions, colle-les dans l'autre IA, puis colle ici toute sa réponse. Désactive sa recherche sur Internet pour que la comparaison reste juste.",
  limites:"Étapes : la durée de l'entraînement ; plus il y en a, plus c'est long, et trop d'étapes peuvent faire apprendre par cœur. Morceau par morceau, c'est un minimum : Atlas continue tant que l'IA progresse, puis garde sa meilleure version. Exemples : combien de tes données servent au maximum. Progrès minimal : en dessous, la nouvelle version est refusée ; à 0, elle doit quand même faire un peu mieux. Sur une autre machine ou un groupe de machines, Atlas reste à 200 étapes et 256 exemples. Les arrêts sur batterie et de durée restent actifs.",
  labo:"Un atelier pour protéger ce qui est à toi. Atlas contrôle seulement ce PC, tes appareils et un site dont tu prouves être responsable. Il n'exploite aucune faille, n'essaie aucun mot de passe et ne lance aucun fichier analysé. Contrôler le système de quelqu'un sans accord est interdit par la loi.",
  pcbcatalogue:"La liste des composants que JLCPCB, un fabricant de cartes, a vraiment en stock : référence, boîtier, prix et notice. Elle vient d'un fichier public, refait chaque jour. Atlas la télécharge une fois, puis cherche sur ton PC : tes recherches ne partent nulle part. Une référence trouvée ici sert à acheter. Elle ne dit pas si la pièce convient à ton circuit : lis sa notice. Atlas ne commande rien.",
  pcbachat:"Tout ce qu'il faut pour monter une carte. Avec le catalogue du commerce, « Proposer les références » cherche une pièce en stock pour chaque ligne. Vérifie le boîtier : deux pièces du même nom peuvent avoir des pattes différentes. Vérifie aussi la tension supportée, surtout pour un condensateur : prends au moins une fois et demie celle du circuit. Les prix sont en dollars, sans livraison. Tes choix sont écrits dans la liste Excel et dans un fichier pour le montage chez JLCPCB.",
  pcbbibliotheque:"Atlas connaît bien une soixantaine de composants : leurs limites, leurs pièges et leur simulation. KiCad en apporte plus de 20 000 autres. Pour ceux-là, Atlas vérifie que chaque broche a sa pastille, et rien de plus : il ne les simule pas et ne connaît pas leurs limites. Ouvre toujours la notice. Les composants faits pour le secteur ne sont pas proposés.",
  pcb:"Un circuit imprimé (PCB) est la plaque qui porte et relie les composants. Ton IA locale écrit la liste des composants et des fils, tu la relis, puis KiCad dessine, trace les pistes et contrôle. Ces contrôles trouvent les erreurs de dessin, pas une idée fausse : fais un essai sur plaque d'essai avant de commander beaucoup de cartes. Tout se passe sur ton PC.",
  pcbkicad:"KiCad est un logiciel libre et gratuit, utilisé par des professionnels. Atlas le télécharge depuis son adresse officielle, vérifie la signature de son éditeur, puis Windows te demande l'autorisation. Le traceur de pistes s'appelle Freerouting. Tu peux désinstaller KiCad depuis l'écran de désinstallation d'Atlas.",
  pcbnouveau:"Dis à quoi sert le circuit, comment il est alimenté et ce qui s'y branche. Reste simple : une petite IA réussit mieux un circuit de dix composants que de cinquante. Une image donne seulement un brouillon : une IA lit mal un schéma chargé, donc compare tout. Les circuits modèles sont les plus sûrs.",
  pcbcircuit:"R1.2 veut dire : la broche 2 de R1. Tous les points écrits sur la même ligne sont reliés ensemble. GND est la masse, le retour du courant. Atlas signale une broche inconnue, un court-circuit, une LED sans résistance, une alimentation oubliée, trop de volts pour une puce ou le courant d'une prise. « Enregistrer » refait ces vérifications.",
  pcbsimulation:"Atlas branche le circuit pour de faux et calcule la suite, comme un oscilloscope. Il invente un essai utile : un bouton est appuyé un moment, la nuit tombe, une sortie de l'Arduino ou de l'ESP32 clignote, un moteur est branché. Tu peux changer chaque réglage. Pour un Arduino Uno, un Nano, un ATmega328P, un Raspberry Pi Pico ou un ESP32, « Programme de la carte » exécute ton vrai programme avec le circuit. Pour les autres cartes, c'est toi qui dis ce que fait chaque sortie. Choisis aussi ce qui alimente la carte : une pile presque vide baisse vite. Ensuite, Atlas refait l'essai jusqu'à 6 fois avec des pièces un peu différentes, entre 5 et 45 °C, car deux pièces identiques ne le sont jamais tout à fait. Les composants sont des modèles simplifiés : un bon résultat est encourageant, ce n'est pas une preuve.",
  pcbchat:"Atlas fait le circuit ici, étape par étape : la liste des composants et des fils, la simulation, puis la carte avec KiCad. Pour changer quelque chose, écris-le dans la discussion, par exemple « ajoute un interrupteur ». Le circuit est aussi rangé dans l'Atelier PCB, où tu peux tout corriger à la main. Relis-le et fais un essai sur plaque avant de payer une carte.",
  pcbcarte:"KiCad contrôle deux fois : le schéma, puis la carte. Tant qu'il trouve une erreur, Atlas ne donne pas de fichier Gerber. Le ZIP Gerber est ce que demande un fabricant de cartes. Vérifie son aperçu avant de payer. Atlas ne commande rien et n'envoie rien.",
  neurolab:"Un atelier séparé du reste d'Atlas pour modifier l'intérieur d'une IA. Ton IA de départ n'est jamais modifiée : chaque essai écrit un nouveau fichier. L'ancienne et la nouvelle répondent aux mêmes 48 questions, et Atlas corrige sans demander l'avis d'une IA. Tout reste sur ton PC.",
  neurolabessai:"Alléger : la même IA dans un fichier plus petit. Mélanger : la moyenne de deux IA de la même famille, par exemple deux variantes de Qwen3 8B. Retirer des couches : une IA plus courte, donc plus rapide, souvent moins bonne. Comparer : fait passer les épreuves à deux IA sans rien créer. Un essai dure de quelques minutes à plus d'une heure selon la taille.",
  neurolabresultats:"La note est le nombre de bonnes réponses. « À peu près pareil » : l'écart peut venir du hasard. Les refus sont comptés à part, car une IA qui refuse moins n'est pas plus intelligente. « Adopter » met la variante par défaut, puis Atlas la teste une fois en service : si elle est moins bonne, il remet la précédente.",
  neurolaboutils:"Intégré : Atlas s'en sert ici. Ailleurs dans Atlas : c'est dans un autre écran. Étudié : Atlas ne l'a pas installé, et la ligne te dit pourquoi.",
  labcibles:"Atlas essaie une trentaine de ports connus, l'un après l'autre, et te dit lesquels répondent. Un port ouvert n'est pas forcément une faille : c'est une porte à vérifier. Pour un site, Atlas te donne un fichier à y déposer : c'est la preuve qu'il est à toi. Il lit ensuite la page d'accueil, le certificat et deux fichiers souvent laissés visibles par erreur.",
  voix:"« Lire », sous une réponse, la lit à voix haute. Atlas utilise les voix de Windows, ou une voix plus naturelle que tu installes ici. Une fois installée, elle marche sans Internet, et rien de ce qui est lu ne quitte ton PC.",
  voixactive:"C'est la voix que tu entends quand tu appuies sur « Lire », ou après une question dictée. « Écouter » lit une phrase d'essai. La première lecture prend quelques secondes, le temps de charger la voix. « Désinstaller » libère la place et revient aux voix de Windows.",
  voixchoix:"Kokoro est légère et tourne sur le processeur : ta carte graphique reste libre pour l'IA. Qwen3-TTS est plus expressive, mais plus lourde : elle partage la carte graphique avec l'IA pendant la lecture, puis rend la mémoire après trois minutes. Les boutons ▶ font écouter un extrait sans rien installer. Si une installation échoue, ta voix actuelle reste en place.",
  mavoix:"Qwen3-TTS écoute ton enregistrement et lit les réponses avec un timbre proche. L'enregistrement reste sur ce PC et tu peux l'effacer. N'enregistre jamais quelqu'un sans son accord : imiter une voix pour tromper est interdit. « Ma voix » apparaît dans la liste quand Qwen3-TTS est installée.",
  labcode:"Atlas lit les fichiers d'un projet et cherche des erreurs connues : injection SQL, secret écrit dans le code, certificat non vérifié. Il ne modifie rien et n'envoie rien. Une alerte peut être fausse, et une faille peut lui échapper.",
  labfichier:"C'est de la rétro-ingénierie : comprendre un programme sans le lancer. Atlas lit son type, ses bibliothèques, ses autorisations, ses textes et, si Docker est installé, ses premières instructions. Le fichier reste sur ton PC et n'est pas gardé. Ce n'est pas un antivirus : l'absence d'alerte ne prouve pas qu'il est sain.",
  labrapports:"Chaque contrôle donne un rapport gardé sur ce PC. Rouge : à corriger vite. Orange : à améliorer. Vert : pour information. « Expliquer » demande à ton IA locale de détailler le risque et la correction : vérifie sa réponse, elle peut se tromper.",
  labdefis:"Des failles inventées, simulées dans Atlas, pour apprendre sans risque. Après chaque défi, tu vois l'explication et surtout la protection. Tu peux aussi les faire passer à ton IA locale : quand elle se trompe, la solution devient une leçon.",
  explorateur:"Atlas choisit une recherche d'après tes objectifs, ouvre des pages, suit quelques liens et écrit une note avec l'adresse de chaque source. Il ne fait que lire : il ne se connecte à aucun compte, n'achète rien, ne publie rien et ne lance aucun fichier.",
  site:"Atlas part de ton lien et suit les rubriques, les discussions page après page, les tutoriels, les cours et les PDF. Il n'utilise aucun moteur de recherche et n'ouvre jamais un autre site, même si une page y renvoie. À la fin, il écrit des fiches par thème et une conclusion : le chat s'en sert pour te répondre. Le tout va dans sa mémoire, sans modifier l'IA elle-même.",
  veille:"À chaque cycle, Atlas prend un thème et un site de ta liste, trouve les pages qui en parlent et les étudie. Tous tes thèmes et tous tes sites passent à tour de rôle. Pour lire un site entier d'un coup, utilise plutôt « Apprendre un site ».",
  veilleprofonde:"Cochée, l'IA locale lit la page entière, suit les liens qui parlent de ton thème sans quitter le site, regarde les schémas et écrit des fiches de savoir-faire. Compte 30 à 60 secondes par page, plus les images. Décochée, Atlas garde seulement le début du texte de chaque page : c'est rapide, mais sans fiche ni image.",
  veillevisites:"Une visite, c'est un thème sur un site. À la visite suivante, Atlas continue avec des pages qu'il n'a pas encore lues et ajoute des fiches. « hors de ton thème » veut dire que la page parlait d'autre chose. Tu peux discuter pendant ce temps, le chat passe avant. « Arrêter la lecture » coupe tout, même une visite qui attend son tour ; un prochain cycle continuera. Une fiche peut contenir une erreur : les sources sont en bas.",
  sitesuivi:"Compte 30 à 60 secondes par page sur une bonne carte graphique : un gros forum prend des heures. Tu peux discuter pendant ce temps, le chat passe avant. Après une fermeture d'Atlas, la lecture reprend toute seule à la page suivante ; après une pause, elle t'attend. « Faire les fiches maintenant » conclut avec ce qui est déjà lu. Les pages réservées aux membres et les sites qui refusent les robots ne sont pas lus.",
  sitereglages:"Les schémas et les photos sont regardés par une IA locale qui voit, et rien n'est envoyé. C'est plus long, et elle peut se tromper sur une valeur : vérifie sur l'image d'origine. Les images hébergées sur un autre site ne sont pas ouvertes. Pour travailler seulement la nuit, choisis par exemple de 23 h à 7 h : Atlas et le PC doivent rester allumés.",
  explorermaintenant:"« Partir » lance une exploration tout de suite. Sans sujet, Atlas prend le prochain objectif de ta page « Direction d'Atlas ». Si tu colles un lien, Atlas te propose plutôt « Apprendre un site ». Tes mots-clés partent vers un moteur de recherche, comme quand tu cherches toi-même. Si tu écris dans le chat, l'explorateur s'interrompt pour te laisser la place, puis reprend.",
  explorerauto:"Atlas doit être ouvert pour explorer. « Il me demande mon accord » : il prépare ses recherches et attend ton feu vert dans le journal. « Il part seul » : il respecte quand même tes horaires, tes sites et ta limite de pages.",
  explorerzone:"Un site interdit ne sera jamais ouvert, même si une autre page y renvoie. Atlas respecte aussi les sites qui refusent les robots ou les IA, et n'ouvre jamais les appareils de ton réseau.",
  agent:"Tu décris un résultat, pas une question. Atlas prépare un plan, utilise un outil à la fois, note tout ce qu'il fait et vérifie avant de dire que c'est fini. Tu peux continuer à discuter : le chat passe avant. Il travaille avec l'IA de ce PC, donc commence par un but court et précis.",
  agentdroits:"Seules les actions cochées sont possibles : ce n'est pas l'IA qui décide, c'est Atlas qui bloque le reste. Il demande toujours ton accord avant d'envoyer, d'acheter ou de publier. « Lancer des commandes » sert à coder : un programme lancé a les mêmes droits que toi sur ce PC, donc Atlas te montre chaque commande avant. Chaque fichier modifié ou supprimé est d'abord copié : « Annuler les changements » remet tout en place.",
  variantes:"Quand Atlas améliore un skill, il garde chaque essai, même moyen. Le suivant peut repartir de n'importe lequel : les bonnes variantes peu essayées passent d'abord. À partir de quatre tests, un sur quatre est mis de côté. L'IA ne le voit jamais, et la nouvelle fiche doit y faire au moins aussi bien que l'ancienne. « Utiliser » met une variante en service, et l'ancienne fiche reste dans « Versions ».",
  ajouts:"Écris dans la discussion « ajoute un minuteur à Atlas », ou décris la fonction ici. L'IA de ton PC écrit un petit module à part. Atlas l'essaie, remplit ses champs, appuie sur ses boutons et corrige, trois essais au plus. Tu l'essaies ensuite, et toi seul l'installes. Un ajout n'a accès ni à Internet, ni à tes fichiers, et une mise à jour ne l'efface pas. Ceux qui marchent servent d'exemple aux suivants.",
  corrigerpanne:"Atlas copie son programme, cherche la cause de cette panne dans la copie, la corrige et lance tous les tests. Il te demande ton accord avant de lancer des commandes. Rien n'est installé : tu relis les lignes changées dans « Le programme d'Atlas », puis tu décides. Une petite IA échoue souvent : le mieux est une IA de plus de 14 milliards de paramètres.",
  programme:"Atlas copie son programme dans tes Documents et travaille dans cette copie. « Tester » la démarre et lance tous ses tests. « Essayer » l'ouvre à côté, avec des données vides. « Installer » te montre chaque ligne changée, puis la met en service au prochain démarrage, après une sauvegarde. Atlas ne peut pas l'installer lui-même, et « Revenir à la version officielle » défait tout.",
  agentmethodes:"Quand tu dis qu'un résultat est bon, Atlas garde la suite d'actions qui y a mené et s'en inspire pour un travail proche. Quand tu dis « à revoir », il garde ta remarque pour éviter la même erreur. Sans ton avis, il n'apprend rien.",
  taches:"À l'heure choisie, Atlas lance le travail et te prévient. Il doit être ouvert et le PC allumé. Pendant une tâche programmée, une action sensible attend quand même ton accord.",
  tachesidees:"Tu as confié à peu près le même travail au moins trois jours différents. Atlas te propose de le programmer. Il ne le fait jamais sans toi.",
  tachesdroits:"Ces permissions restent celles que tu choisis ici : Atlas ne peut pas les changer. N'ouvre que ce dont la tâche a besoin.",
  accestotal:"« Accès total » ouvre tous les disques d'un coup. Atlas peut alors y lire, y ranger et y travailler si tu lui confies un travail. Rien ne démarre tout seul : tu lances l'apprentissage ou le rangement plus bas. Pour un NAS ou un autre PC, écris son partage, par exemple \\\\NAS\\Documents. « Tout fermer » coupe tout de suite, même au milieu d'un travail.",
  protections:"C'est Atlas qui bloque, pas l'IA : un texte piégé dans un fichier ne peut pas couper une protection. Garde surtout les deux premières. Tu peux en couper une ici, pour toujours, ou dans « Confier un travail », pour un seul travail. Les fichiers d'Atlas lui-même restent toujours protégés.",
  taillesfichiers:"Choisis jusqu'à quelle taille Atlas accepte un fichier, un dossier ou un import dans la mémoire. « Sans limite » retire la limite : seuls le disque et la mémoire de ce PC comptent alors, et un fichier trop gros pour eux est refusé avec la raison. Un gros fichier est plus long à lire, surtout un scan, un son ou une vidéo.",
  toutreprendre:"Un seul bouton refait ce qu'Atlas a appris : tes documents et leurs fiches, les sites, l'apprentissage web, puis l'index. À la fin, il met de côté les textes en double et garde le plus complet. Avant de commencer, tu vois les nombres et le temps estimé, et tu coches ce que tu veux. « Seulement ce qui était coupé » ne refait que les textes incomplets. Rien n'est vidé : chaque texte sert jusqu'à son remplacement, et ce que tu as corrigé reste. Une page disparue d'Internet garde son ancien texte et passe dans une liste. Un document importé à la main est à importer de nouveau s'il avait été coupé.",
  pcaident:"Chaque PC relié dans ton Mini-datacenter écrit alors une partie des fiches, avec sa propre IA. Le texte des documents lui est envoyé par la liaison chiffrée. Jamais à un téléphone, ni à un service en ligne. Décoché au départ. Si un PC s'éteint, celui-ci reprend son travail.",
  apprendrepc:"Tes dossiers personnels passent en premier, du plus récent au plus ancien. Un disque entier demande des heures, parfois des jours : le chat passe avant, et la lecture reprend après une fermeture. Un fichier déjà connu n'est pas ajouté deux fois. Ensuite, Atlas repasse une fois par jour pour les nouveautés.",
  rangerpc:"Atlas prend les fichiers en vrac du dossier et propose des sous-dossiers. Tu vois la liste, tu décoches ce que tu veux, puis tu valides. Les fichiers identiques vont dans « Doublons à vérifier », rien n'est supprimé. Un dossier de projet ou de logiciel n'est jamais défait. « Annuler » remet tout en place.",
  journalpc:"Chaque action d'Atlas sur tes fichiers et tes logiciels, la plus récente en haut. Le contenu des fichiers n'y est pas écrit. « Annuler » remet les fichiers d'un travail ou d'un rangement comme avant.",
  acces:"Chaque accès se donne ici, se coupe ici, et reste sur ce PC. Pour chaque travail, tu coches en plus ce qu'Atlas a le droit d'utiliser.",
  diagnosticsmodeles:"Cet écran sert à vérifier le moteur qui fait tourner tes IA et à choisir la carte graphique. Si tout est « Connecté », tu n'as rien à changer. Pour installer une IA, passe plutôt par « Catalogue IA ».",
  contexte:"Le contexte est la quantité de texte que l'IA garde sous les yeux : la discussion, tes fichiers et sa réponse. Trop petit, elle oublie le début. Trop grand, elle remplit la mémoire et ralentit. « Automatique » convient presque toujours.",
  souvenirs:"Ce sont de courtes phrases sur toi : tes goûts, ton matériel, ta façon de travailler. Au départ, la liste est vide. Atlas la remplit au fil des discussions, ou tu l'écris toi-même. Elle reste sur ce PC. Pour lui apprendre un sujet, donne-lui plutôt des documents dans « Mémoire locale ».",
  studio:"Tu décris un programme. Atlas écrit des tests, puis le code, le lance dans un espace isolé et corrige ses erreurs. Il lui faut Docker, que « Tout installer » ajoute. Pour un petit bout de code, demande-le plutôt dans le chat.",
  projet:"Un projet réunit des conversations sur un même sujet. Elles partagent les mêmes consignes, les mêmes fichiers et un résumé des décisions. Ailleurs, Atlas ne se sert pas de ces consignes.",
  projetmemoire:"C'est un résumé de ce que tu as décidé dans ce projet. Atlas le relit avant de répondre. S'il se trompe, corrige le texte, puis appuie sur « Enregistrer ».",
  rig:"Un rig est un PC avec plusieurs cartes graphiques. Cet écran prépare un programme par carte. Avec une seule carte, tu n'en as pas besoin. Pour réunir plusieurs appareils, « Mini-datacenter » est plus simple.",
  clusterintelligent:"Réglages avancés pour répartir un seul modèle entre plusieurs PC, ou brancher un autre moteur déjà installé. Avec un seul PC, tu peux ignorer cet écran. Pour réunir tes appareils, « Mini-datacenter » est plus simple.",
  evolutive:"Un second système, à côté de l'IA qui te parle, crée de petits réseaux de neurones et apprend seul. Il est expérimental et éteint au départ. Pour regarder sans rien changer au chat, choisis « Observation ». « Revenir au mode classique » arrête tout.",
  google:"Google ne laisse pas une application comme Atlas lire ta boîte sans une clé à toi. Tu la crées une seule fois, en dix minutes environ. Atlas la garde chiffrée sur ce PC. Il peut lire et, si tu le permets, écrire un mail, un rendez-vous ou un fichier. Il te montre et te demande avant chaque envoi. Il n'apprend rien de tes mails.",
  navigateur:"Atlas ouvre une page, la lit, remplit un champ ou clique. Il refuse tout site absent de la liste, tes appareils et les adresses privées. Avant un bouton qui envoie, achète, publie ou supprime, il te demande. Il ne remplit jamais un mot de passe ni une carte bancaire.",
  controlepc:"Atlas lit le texte et les boutons d'une fenêtre, comme un lecteur d'écran. Les réglages de Windows, les mots de passe, les terminaux et les navigateurs sont interdits d'office. « Voir l'écran » ajoute l'image : une IA de ce PC cherche l'endroit, vérifie, puis clique. C'est plus lent et moins sûr que la lecture directe. Il demande avant de payer, d'envoyer, de publier ou de supprimer. Échap, tenue une demi-seconde, arrête tout.",
  travaildistance:"L'Atlas de l'autre PC fait le travail lui-même, avec ses logiciels permis, ses lieux ouverts et ses protections. Il faut l'avoir permis sur ce PC-là, dans « Mes autres PC ». Tu suis les étapes et tu réponds à ses demandes d'ici. Coupe l'interrupteur, ou tiens Échap sur l'autre PC, et tout s'y arrête. La liaison est chiffrée.",
  fiches:"Une fiche explique comment faire une chose : quand s'en servir, les étapes, ce qu'il faut éviter et comment vérifier. Quand ta question en parle, Atlas la donne à ton IA et la cite sous la réponse. Elle est retrouvée tout de suite, gardée dans tes sauvegardes et visible en 3D dans Neural Live. « Éteindre » la met de côté, « Supprimer » l'efface pour de bon. Tes fiches restent sur ce PC : « Partager l'apprentissage » ne les envoie pas.",
  fichesia:"Ton IA locale range tes explications dans les cases. Elle peut oublier un point ou mal le comprendre : relis tout, corrige, puis enregistre. Rien n'est gardé avant.",
  fichesprompt:"Copie ce prompt dans n'importe quelle IA, puis colle sa réponse ici. Atlas la range dans les cases, sans IA. Une autre IA peut se tromper ou inventer : la fiche reste « à vérifier » tant que tu ne l'as pas validée. Atlas le signale alors à ton IA, et ne s'entraîne pas dessus. N'écris rien de privé dans l'autre IA.",
  fichescases:"Le sujet compte le plus : mets-y les mots de tes futures questions. Écris une étape par ligne, Atlas met les numéros. Pour un détail ou une commande, commence la ligne par deux espaces : elle reste avec l'étape d'avant. N'écris pas de mot de passe.",
  indexmemoire:"Atlas lit en entier le contenu de tes fiches, pages, notes et documents, et retient de quoi chacun parle. Un petit modèle local relie ensuite ta question aux bons passages, même sans mot commun : « faire payer le joueur » trouve du code en anglais. Le nom d'un fichier importé ne compte pas. L'index se remplit petit à petit sur le processeur, le chat passe avant, et il reprend après un redémarrage. Une seule pression sur « Créer l'index » suffit : ensuite, une fiche créée ou modifiée est indexée en quelques secondes. Pendant un gros index, la relecture, l'apprentissage web et l'intelligence évolutive attendent leur tour ; « Pause » les laisse repartir. « Vérifier avec une recherche » est facultatif et montre ce qu'Atlas donnerait à l'IA. Le lexique montre les mots qu'il relie, et tu peux le corriger.",
  relirememoire:"Ton IA locale lit les textes de la liste et donne un avis : bon, douteux ou hors sujet. L'état et la barre s'affichent ici, en haut du chat et dans la fenêtre noire. La relecture et l'index sont deux choses séparées ; si les deux sont lancés, l'index passe d'abord. Atlas trouve lui-même les textes en double. Les fiches d'Atlas passent d'abord, tes documents en dernier. L'IA peut repérer un texte confus ou inutile, mais elle ne peut pas garantir qu'un fait est vrai. « Éteindre » : Atlas ne s'en sert plus pour répondre, mais rien n'est supprimé, et « Annuler » revient en arrière. Le chat passe avant, et tu peux mettre en pause ou fermer Atlas.",
  creations:"Chaque brique est une chose qu'Atlas a fabriquée, seul ou à ta demande : un réseau, un skill, une fiche de lecture, un souvenir. Éteinte, elle ne sert plus et Atlas ne la refait pas. Supprimée, elle attend dans la corbeille : tu peux la reprendre ou l'effacer pour de bon. Tes documents, tes discussions et tes projets ne sont pas ici.",
  routes:"Atlas mesure le temps de chaque étape, puis essaie des chemins plus courts : charger l'IA pendant que tu écris, garder le début d'une discussion, chercher à deux endroits en même temps, un petit réseau qui sait quand Internet est inutile. Il compare avec et sans. Il garde ce qui est nettement plus rapide sans réponse plus souvent à côté, et annule le reste. Seules des durées sont notées, jamais tes textes. Il ne peut pas toucher aux protections, et « Tout arrêter » coupe tout. La vitesse d'écriture dépend de ton matériel : une route ne la change pas.",
  reflexes:"Pour quelques petites questions, Atlas crée un réseau de neurones de poche avec tes corrections. Il l'essaie en silence à côté de sa méthode habituelle, sur des cas qu'il n'a jamais vus. S'il fait nettement mieux, il te le propose. S'il baisse ensuite, il est retiré tout seul. Ces réseaux conseillent Atlas, ils ne remplacent pas ton IA.",
  savoirdiagnostic:"Choisis ta console ou ta manette : Atlas pose une question à la fois et s'arrête sur la pièce à contrôler. Quand il demande une mesure, écris ce qu'affiche ton multimètre : il choisit la suite. Tout vient des fiches et de leurs sources, sans IA ni connexion. Tes réponses restent sur ce PC, tu peux reprendre demain. C'est une piste sérieuse, pas une certitude.",
  savoir:"Une petite IA se trompe vite sur une valeur ou une panne. Quand ta question en parle, Atlas lui donne donc les fiches utiles, affiche les dangers avant la réponse et les fiches avec leurs liens en dessous. Une fiche résume des sources lues une par une. Elle ne remplace ni la notice de ton appareil, ni un professionnel pour le 220 V.",
  savoirbibliotheques:"Ce sont des copies complètes de grands sites : guides iFixit, questions et réponses d'ingénieurs, cours. Elles viennent de Kiwix, un projet libre. Atlas contrôle le fichier, puis le lit sans Internet. Les pages en anglais servent aussi : ton IA traduit les mots cherchés et te répond en français. Les avis viennent d'internautes et peuvent se tromper.",
  savoirsites:"Ces sites sont utiles pour l'électronique, dans plusieurs langues. « Apprendre » ouvre « Apprendre un site » avec l'adresse déjà remplie : Atlas lit alors le site petit à petit et en tire des fiches en français. Certains sites refusent d'être lus par un programme, Atlas te le dit.",
  parc:"Tes appareils se relient à ce PC par un lien chiffré, avec une invitation valable une fois. Tu choisis ce que chacun prête : cœurs, mémoire, batterie, température. Chez toi, le Wi-Fi suffit ; dehors, passe par Tailscale. Un téléphone déjà relié à Atlas prête sa puissance quand tu appuies sur « Utiliser sa puissance », puis sur « Prêter sa puissance » dans sa page. Atlas ne passe jamais par un service sur Internet.",
  parcmode:"Automatique garde la répartition la plus rapide pour une réponse habituelle. Performance fait pareil sans jamais mettre un appareil au repos. Intensif fait travailler tes appareils sans temps mort, avec des réseaux plus grands et la carte graphique de tes autres PC. Capacité maximale libère la mémoire de ce PC en utilisant les appareils. Économie d'énergie choisit la réponse qui consomme le moins et laisse dormir les appareils. Apprentissage continu lance de petites expériences, au plus une par quart d'heure.",
  parcauto:"Un téléphone, une tablette ou un PC relié à Atlas se met au travail dès sa connexion, sans bouton. S'il a assez de mémoire, il reçoit une seule fois une petite IA de 1,3 à 2,5 Go, en wifi pour un téléphone. Il prend alors des notes sur des pages web, même pendant que tu discutes. Sur un téléphone, la page d'Atlas doit rester ouverte. « Arrêter » sur l'appareil passe avant ce réglage.",
  parcreparti:"Une IA trop grosse pour ce PC peut poser une partie de ses couches, ou des experts d'un modèle MoE, sur d'autres appareils. Le réseau ralentit souvent : Atlas essaie chaque façon pour de vrai et garde la plus rapide, parfois ce PC seul. Si un appareil disparaît, la réponse reprend sans lui.",
  parcappareils:"Le pourcentage compare le processeur de l'appareil à celui de ce PC, avec la même mesure. « Estimés » veut dire que l'appareil ne sait pas mesurer ses watts : c'est un ordre de grandeur. Un appareil trop chaud, ou dont la batterie baisse, s'arrête tout seul.",
  parcreseaux:"Le concours entraîne huit petits réseaux différents en même temps et élimine les moins bons. L'entraînement en commun donne à chaque appareil sa part des exemples, puis fait la moyenne. Le perfectionnement poursuit un réseau sauvegardé. L'entraînement intensif donne à chaque appareil un nouveau réseau à sa taille dès qu'il a fini : 10 minutes par cycle. Les cycles (1–1 000) et le multiplicateur (×1–×10) prolongent le travail par petites étapes. Si le démarrage automatique est coché et autorisé, un appareil prêt à calculer déclenche une expérience ; les appareils suivants rejoignent les tâches. Ce sont des réseaux de poche pour l'usine neuronale d'Atlas : ils ne remplacent pas ton IA du chat. Si une machine s'éteint, une autre reprend son entraînement au dernier point gardé.",
  parcpetites:"Cette case concerne les travaux difficiles, comme ceux du professeur ou d'un agent. Quand tu discutes, un appareil équipé d'une IA peut avancer un travail de fond à la place du PC. Sans cette case, Atlas n'accepte qu'une IA au moins à moitié aussi grosse que la tienne, pour garder la qualité.",
  parcrejoindre:"Ce PC devient un appareil d'un autre Atlas : il lui prête sa puissance, et chacun te demande ce que tu veux partager. Tes discussions et tes fichiers ne partent jamais. Le plus simple est « Mes autres PC » : une invitation d'un clic. Coller une ligne reste possible si les deux PC ne se voient pas.",
  savoirpartage:"Chaque PC choisit ce qu'il donne et ce qu'il reçoit. Il faut les deux accords, puis le partage continue tout seul, chaque minute. Les types privés ne sont jamais cochés d'avance : pour eux, tu dis aussi si l'autre PC peut les transmettre à tes autres PC reliés. Tes discussions ne partent jamais. Un réseau de neurones reçu repasse l'examen ici, un skill reçu arrive éteint. Si deux versions existent, la plus récente gagne et l'ancienne reste dans « Versions remplacées ».",
  reseaucalcul:"Un PC accepté une fois se reconnecte tout seul, au démarrage d'Atlas comme au retour du réseau. L'interrupteur le met en pause : il garde sa place et sa liaison, mais ne reçoit plus de travail. « Retirer » coupe la liaison pour de bon. Avec « Experts réseau », chaque PC activé donne aussi un avis avec sa propre IA.",
  autrespc:"Atlas cherche les PC de ton compte Tailscale où Atlas est ouvert. « Inviter » affiche une demande sur l'autre PC, avec un code identique sur les deux écrans. Rien n'est prêté avant un accord là-bas, pour quelques heures ou pour toujours.",
  puissancepretee:"La part de ce PC que l'autre peut utiliser au plus. Elle règle le nombre de cœurs, la mémoire et la mémoire graphique prêtés. Une carte graphique ne se ralentit pas : après chaque texte écrit, elle se repose le temps qu'il faut pour respecter cette part en moyenne. Si l'autre PC a choisi un autre réglage, le plus bas gagne. « Quand tu te sers de cette machine » : Intelligent continue pendant que tu bouges la souris, écris ou regardes une vidéo, et baisse sa part si un jeu ou un gros logiciel a besoin de puissance. Toujours à fond ne baisse pas. La chaleur, la batterie et une mémoire presque pleine mettent toujours en pause. « Continuer le travail si l'autre PC s'éteint » : ce PC garde une copie de l'expérience en cours. Sans nouvelles pendant une minute, il la continue, sans dépasser cette puissance, puis rend le résultat au retour de l'autre.",
  invitations:"Par Tailscale, la demande passe par ton réseau privé, chiffrée, sans rien ouvrir dans le pare-feu. Tailscale connaît le nom et l'adresse de tes appareils, jamais ce qu'ils s'échangent. Sans Tailscale, coche la deuxième case sur les deux PC : tout reste alors sur le réseau de la maison, et Windows peut demander une autorisation la première fois.",
  noyau:"Le dessin est la vue Atlas Neural Live en plus petit : chaque point est un élément réel d'Atlas, plus lumineux quand il travaille. Dessous, tes appareils un par un. Un appareil relié calcule dès que sa page est ouverte. « Télécommande seulement » veut dire que le partage a été arrêté dessus ; « Utiliser sa puissance » le lui redemande. Pour un téléphone, « Atlas » est la part de processeur que le calcul utilise. Android et iOS ne donnent pas à une page le reste de sa charge, ni sa mémoire libre : Atlas ne les invente pas.",
  "neural-live":"Chaque point est un élément réel : un programme, un cœur du processeur, une carte graphique, une IA, un expert, une note, un appareil. Sa taille et l'éclat de sa couleur suivent sa mesure. Le fond suit le thème choisi dans « Apparence & mode ». Au centre, en doré : le cœur d'Atlas, avec son IA et ses propres neurones ; ceux qui clignotent sont nés depuis moins de 24 heures. En orange : les autres IA. En violet : la mémoire, où une fiche pâle n'est pas encore indexée. En fuchsia : le lexique. Avec la qualité « Maximale », chaque neurone et chaque élément de la mémoire a son point, et les totaux sont écrits sous le dessin. En vert : les essais non retenus et les anciens réseaux, avec leurs neurones, comptés à part. En vert citron : les skills, rangés par thème. Une branche qui grossit pousse ses voisines. Après une question, le « Chemin de la réponse » allume ce qui a été donné à l'IA. Un anneau épais orange veut dire « attend », un rouge « bloqué » : clique pour lire pourquoi. Tes autres PC reliés ont leur propre 3D à côté, en nombres seulement ; « Ressources » y emmène. Un fin anneau vide veut dire « pas mesurable » : Ollama, par exemple, ne dit pas quels experts il choisit. Une impulsion est un échange qui vient d'avoir lieu, et tu le retrouves dans le tableau du bas. Autour du processeur, de la carte graphique et du disque, les boules montrent leur travail : plus il est fort, plus elles sont nombreuses et rapides. Windows ne compte pas ces transferts un par un : une boule n'est donc pas un paquet précis. Tes textes, tes mots de passe et tes codes y sont masqués par « ·· ». Rien n'est lu quand aucune vue n'est affichée.",
  telephone:"Ton PC reste fermé à Internet. Tailscale crée un lien chiffré entre tes seuls appareils. Le code est différent : c'est la clé d'Atlas. Il prouve une seule fois que ce téléphone est le tien, et il est valable 5 minutes. Le PC doit être allumé et Atlas ouvert.",
  telephones:"Un téléphone peut discuter, répondre à une demande, lancer une tâche déjà prête, prêter sa puissance quand tu l'acceptes dessus et tout arrêter. Il ne peut ni changer un réglage, ni donner une permission. Retire un téléphone perdu : il perd l'accès tout de suite.",
  partage:"La page contient les questions et les réponses, sans tes fichiers joints ni la réflexion de l'IA. Atlas cache ce qu'il reconnaît, mais il peut en oublier : relis l'aperçu avant d'envoyer.",
  connecteurdistant:"Un connecteur en ligne tourne chez son éditeur, pas sur ton PC. Colle son adresse, puis « Se connecter » : la page du service s'ouvre dans ton navigateur. Ce qu'Atlas envoie à ses outils part chez cet éditeur.",
  plugins:"Un plugin réunit des méthodes et des outils pour un logiciel ou un service. Quand ta demande s'y prête, Atlas choisit parmi tes plugins allumés, le démarre, puis l'arrête après quelques minutes. Il l'écrit toujours sous sa réponse. « Vérifié » : Atlas l'a installé et fait travailler. « Non vérifié » : personne ne l'a essayé pour Atlas. « En veille » : prêt. « Bloqué » : il lui manque une clé, ou son dernier essai a échoué. Un programme installé tourne avec tes droits : n'ajoute que ce en quoi tu as confiance.",
  pluginajout:"Atlas accepte les plugins au format de Claude et de Codex, un connecteur MCP, ou un simple dossier de skills. Il en garde une copie, lit sa fiche et le retrouve dès ta question suivante. Son programme ne s'installe et ne se lance que quand tu l'allumes. Les actions automatiques d'un plugin (« hooks ») sont ignorées. Une adresse GitHub peut aussi être celle d'un catalogue : tous ses plugins apparaissent alors dans la liste.",
  plugindomaines:"Atlas ne choisit aucun métier à ta place. Coche tes domaines pour voir leurs plugins en haut de la liste. Tu peux changer quand tu veux, et la recherche regarde toujours partout. « (vide) » : aucun plugin connu dans ce domaine pour l'instant.",
  packs:"Un pack ajoute plusieurs choses d'un coup. Les plugins de Claude Code ont la même forme. Rien ne se lance à l'installation : les skills et les connecteurs arrivent éteints, sans leurs scripts, et tu actives ce que tu veux. Ton propre pack ne contient jamais tes clés.",
  atelierpage:"L'IA a écrit le contenu, Atlas fournit le design. « Design » change le style, « Retoucher » modifie un élément que tu cliques, « Ajouter » pose un bloc ou une page. Le bouclier dit si tout est lisible. Tes changements restent sur ce PC et s'annulent avec les flèches.",
  couleurspage:"Choisis une couleur, ou une image : Atlas y cherche les couleurs principales, sans l'envoyer nulle part. Il accorde les autres couleurs et fonce ou éclaircit la tienne si un texte devenait illisible.",
  ambiancesite:"Atlas lit cette page sur Internet et en reprend les couleurs, le genre de police et la forme des boutons. Il ne copie ni textes, ni images, ni logo. Le résultat est approchant.",
  sitepages:"Chaque page garde le même style, et le menu se met à jour tout seul. « Télécharger le site » donne un dossier prêt à copier chez un hébergeur. Atlas ne met rien en ligne lui-même.",
  explorerfiches:"Atlas rassemble ses notes en une fiche. Chaque point cite sa page, et dit si plusieurs sites le confirment ; un point sans preuve est retiré. S'il trouve une méthode d'au moins trois étapes sur deux sites, il en fait un skill. Le niveau choisi dans « Skills et agents » décide s'il s'active seul ou attend ton accord.",
  iaautrespc:"Copie une IA d'un PC relié vers celui-ci, sans la télécharger de nouveau d'Internet. Sur l'autre PC, il faut d'abord permettre la copie, ici même. La liaison est chiffrée, chaque fichier est vérifié, et une coupure ne fait rien perdre. Une IA déjà installée n'est jamais remplacée.",
  explorerjournal:"Chaque exploration y est notée : recherches, pages ouvertes ou refusées, et ce qu'Atlas en a retenu. La fiche et le skill qui en sortent y sont aussi. Une page peut se tromper ou contenir un piège : vérifie les informations importantes. Effacer le journal ne supprime pas les notes, qui restent dans « Mémoire locale ».",
};
function toggleInfo(b,text,host){
  const open=host.querySelector(":scope > .info-text");
  if(open){open.remove();b.setAttribute("aria-expanded","false");if(open.dataset.text===text)return}
  const p=el("p","info-text",text);p.dataset.text=text;p.setAttribute("role","note");host.append(p);b.setAttribute("aria-expanded","true");
}
function infoButton(text,name,host){
  const b=el("button","info","i");b.type="button";b.setAttribute("aria-label","À quoi sert "+name+" ?");b.setAttribute("aria-expanded","false");
  b.addEventListener("click",e=>{e.preventDefault();toggleInfo(b,text,host)});return b;
}
document.querySelectorAll("button[data-info]").forEach(b=>{
  b.setAttribute("aria-expanded","false");
  b.addEventListener("click",e=>{
    if(b.closest("summary")){e.preventDefault();b.closest("details").open=true}   // lire l'aide ne referme pas le bloc
    const head=b.closest(".nl-head");if(head){toggleInfo(b,INFOS[b.dataset.info],head);return}
    const near=b.closest(".panel-heading")||b.closest("p.hint,h3,h4,label,summary,.dialog-header > div")||b.parentElement;let box=near.nextElementSibling;
    if(near.matches(".dialog-header > div")){toggleInfo(b,INFOS[b.dataset.info],near);return}
    if(!box||!box.classList.contains("info-slot")){box=el("div","info-slot");near.after(box)}
    toggleInfo(b,INFOS[b.dataset.info],box);
  });
});
function providerInfo(p){
  const parts=[p.label+" est un hébergeur"+(p.country?" ("+p.country+")":"")+" : ses ordinateurs font fonctionner "+(p.models.length?p.models.slice(0,3).map(m=>m.label).join(", ")+(p.models.length>3?" et d'autres IA":""):"plusieurs IA")+"."];
  parts.push("Limite gratuite : "+p.quota+".");
  if(!p.needs_key)parts.push(p.manual?"Aucun compte à créer : appuie sur « Activer ».":"Aucun compte à créer : il marche dès que les IA en ligne sont autorisées.");
  else parts.push("Il faut un compte gratuit : appuie sur « Créer une clé », inscris-toi, copie la clé et colle-la ici.");
  if(!p.verified)parts.push("« Non vérifié » veut dire que je n'ai pas pu confirmer qui le gère ni ce qu'il fait de tes demandes. Atlas ne l'utilise que si tu l'actives. N'y envoie rien de personnel.");
  if(p.note)parts.push(p.note);
  return parts.join(" ");
}
function onlineProvider(p){
  const row=el("div","online-provider");const head=el("div","online-provider-head");const name=el("strong","",p.label);
  name.append(" ",infoButton(providerInfo(p),p.label,row));
  const state=p.ready?(p.needs_key?"Connecté "+p.hint:"Prêt, sans clé"):p.has_key?"Coupé":"Clé à ajouter";
  const pills=el("span","online-pills");if(!p.verified)pills.append(el("span","pill warn","Non vérifié"));pills.append(el("span","pill"+(p.ready?"":" off"),state));
  head.append(name,pills);
  row.append(head,el("small","","Gratuit : "+p.quota+". "+p.note));
  const act=el("div","online-key");
  if(p.has_key){
    if(p.manual&&!p.ready)act.append(button("Activer",async e=>{
      if(!confirm("Activer "+p.label+" ? "+p.note+" N'y envoie rien de personnel."))return;
      e.target.disabled=true;e.target.textContent="Activation…";
      if(await onlineSave("/api/online/activate",{provider:p.id,on:true}))$("online-feedback").textContent=p.label+" est activé.";
    },"primary"));
    if(p.ready)act.append(button("Tester la connexion",async e=>{
      e.target.disabled=true;e.target.textContent="Test en cours…";let r=null;
      try{r=await api("/api/online/test",{provider:p.id})}catch(err){dialogError(err)}
      await loadOnline().catch(()=>{});$("online-feedback").textContent=r?r.tested:"";
    },"secondary"));
    if(p.manual&&p.ready)act.append(button("Désactiver",()=>onlineSave("/api/online/activate",{provider:p.id,on:false}),"secondary"));
    if(p.from_system)act.append(el("small","","Clé définie dans Windows"));
    else if(p.needs_key)act.append(button("Retirer la clé",()=>{if(confirm("Retirer cette clé d'Atlas ?"))onlineSave("/api/online/key",{provider:p.id,key:""})},"secondary"));
  }else{
    const field=(type,label)=>{const i=el("input");i.type=type;i.autocomplete="off";i.placeholder=label;i.setAttribute("aria-label",label+" "+p.label);act.append(i);return i};
    const account=p.account_label?field("text",p.account_label):null;const key=field("password","Colle ta clé gratuite ici");
    const save=button("Vérifier et enregistrer",async()=>{
      if(!key.value.trim()||account&&!account.value.trim())return;
      if(!p.verified&&!confirm("Connecter "+p.label+" ? "+p.note+" N'y envoie rien de personnel."))return;
      save.disabled=true;save.textContent="Vérification…";key.blur();
      const typed=[key.value.trim(),account?account.value.trim():""];
      if(await onlineSave("/api/online/key",{provider:p.id,key:typed[0],account:typed[1]}))$("online-feedback").textContent=p.label+" est connecté.";
    },"primary");
    key.addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();save.click()}});
    const link=el("a","","Créer une clé");link.href=p.url;link.target="_blank";link.rel="noopener noreferrer";
    act.append(save,link);
  }
  row.append(act);return row;
}
const ONLINE_GROUPS=[
  ["pret","Prêts à l'emploi",p=>p.ready],
  ["simple","À activer, sans compte",p=>!p.ready&&p.has_key],
  ["cle","Avec une clé gratuite",p=>!p.has_key&&p.verified],
  ["inconnu","Avec une clé gratuite, non vérifiés",p=>!p.has_key&&!p.verified],
];
function renderOnline(){
  const d=online.data;
  $("online-enabled").checked=d.config.enabled;$("online-learn").checked=d.config.learn;
  $("online-state").textContent=d.config.enabled?"Actives":"Coupées";$("online-state").classList.toggle("off",!d.config.enabled);
  const box=$("online-providers");
  if(!box.contains(document.activeElement)||document.activeElement.tagName!=="INPUT"){
    const open=new Set([...box.querySelectorAll("details[open]")].map(x=>x.dataset.group));const first=!box.children.length;
    box.replaceChildren(...ONLINE_GROUPS.map(([id,title,test])=>{
      const rows=d.providers.filter(test);if(!rows.length)return null;
      const g=el("details","online-group");g.dataset.group=id;g.open=open.has(id)||first&&id==="pret";
      const list=el("div","notes-list");list.append(...rows.map(onlineProvider));g.append(el("summary","",title+" ("+rows.length+")"),list);return g;
    }).filter(Boolean));
  }
  const models=$("online-models");models.replaceChildren();
  for(const p of d.providers.filter(p=>p.ready))for(const m of p.models){
    const row=el("div","online-model");const l=el("label","mt-item");const check=el("input");check.type="checkbox";check.checked=m.allowed;check.value=m.name;
    check.addEventListener("change",()=>{
      const shown=[...models.querySelectorAll("input")];const names=new Set(shown.map(x=>x.value));
      onlineSave("/api/online/config",{excluded:[...d.config.excluded.filter(x=>!names.has(x)),...shown.filter(x=>!x.checked).map(x=>x.value)]});
    });
    l.append(check,document.createTextNode(m.label),el("small","",p.label+" · "+m.today+" aujourd'hui"+(m.paused?" · "+m.paused:"")));
    const line=el("div","online-model-line");line.append(l,infoButton(m.info+" Hébergée par "+p.label+".",m.label,row));row.append(line);models.append(row);
  }
  $("online-lessons-total").textContent=d.lessons.total;$("online-lessons-total").classList.toggle("off",!d.lessons.total);$("online-lessons-clear").disabled=!d.lessons.total;
  const list=$("online-lessons");list.replaceChildren();
  if(!d.lessons.items.length)list.append(el("p","hint","Aucune leçon pour l'instant."));
  for(const it of d.lessons.items){
    const item=el("div","note-item");const text=el("div");
    text.append(el("strong","",it.question.slice(0,160)),el("small","",[it.model,{chat:"Chat",studio:"Studio",recherche:"Recherche",professeur:"Professeur",labo:"Labo sécurité"}[it.source]||it.source,it.verified?"tests réussis":"non vérifiée",it.trainable?"entraînement possible":"mémoire seulement"].join(" · ")));
    const read=button("Lire",async()=>{try{const n=await api("/api/note?id="+it.id);const old=item.querySelector("pre");if(old)old.remove();else item.append(el("pre","lesson-text",n.text))}catch(e){dialogError(e)}});
    item.append(text,read,button("Supprimer",async()=>{if(await onlineSave("/api/online/lessons/delete",{id:it.id}))loadNotes().catch(()=>{})}));list.append(item);
  }
}
$("online-open").addEventListener("click",async()=>{try{await loadOnline();$("online-dialog").showModal()}catch(e){popError(e)}});
$("online-enabled").addEventListener("change",()=>onlineSave("/api/online/config",{enabled:$("online-enabled").checked}));
$("online-learn").addEventListener("change",()=>onlineSave("/api/online/config",{learn:$("online-learn").checked}));
$("online-lessons-clear").addEventListener("click",async()=>{if(confirm("Effacer toutes les leçons des IA en ligne ? Un modèle déjà entraîné ne les oublie pas."))if(await onlineSave("/api/online/lessons/delete",{all:true}))loadNotes().catch(()=>{})});
$("model").addEventListener("change",updatePrivacy);
// --- Mémoire personnelle et styles (v0.9.2) ---
const personal={data:null};
async function loadPersonal(){
  const d=await api("/api/personal");personal.data=d;
  $("personal-count").textContent=d.facts.length;
  const sel=$("reply-style");const cur=d.settings.style;
  if(sel.options.length!==d.styles.length){sel.replaceChildren();for(const st of d.styles)sel.append(new Option(st.label,st.id))}
  sel.value=cur;
  $("personal-enabled").checked=d.settings.enabled;$("personal-auto").checked=d.settings.auto;$("personal-auto").disabled=!d.settings.enabled;
  if(document.activeElement!==$("personal-custom"))$("personal-custom").value=d.settings.custom_style||"";
  renderPersonal();return d;
}
function renderPersonal(){
  const box=$("personal-list");box.replaceChildren();const facts=personal.data?.facts||[];
  if(!facts.length)box.append(el("p","hint","Aucun souvenir pour l'instant."));
  for(const f of facts){
    const item=el("div","note-item");const text=el("div");
    text.append(el("strong","",f.text),el("small","",({manuel:"Ajouté par toi",chat:"Demandé dans le chat",auto:"Appris automatiquement"}[f.source]||f.source)+(f.off?" · éteint dans « Créations d'Atlas »":"")));
    const edit=button("Modifier",async()=>{const v=prompt("Modifier le souvenir :",f.text);if(v===null)return;try{await api("/api/personal/update",{id:f.id,text:v});await loadPersonal()}catch(e){dialogError(e)}});
    const del=button("Oublier",async()=>{try{await api("/api/personal/delete",{id:f.id});await loadPersonal()}catch(e){dialogError(e)}});
    item.append(text,edit,del);box.append(item);
  }
}
$("personal-open").addEventListener("click",async()=>{try{await loadPersonal();$("personal-dialog").showModal()}catch(e){popError(e)}});
$("personal-add").addEventListener("click",async()=>{const v=$("personal-new").value.trim();if(!v)return;try{await api("/api/personal/add",{text:v});$("personal-new").value="";await loadPersonal()}catch(e){dialogError(e)}});
$("personal-new").addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();$("personal-add").click()}});
$("personal-enabled").addEventListener("change",async()=>{try{await api("/api/personal/config",{enabled:$("personal-enabled").checked});await loadPersonal()}catch(e){dialogError(e)}});
$("personal-auto").addEventListener("change",async()=>{try{await api("/api/personal/config",{auto:$("personal-auto").checked})}catch(e){dialogError(e)}});
$("personal-clear").addEventListener("click",async()=>{if(!confirm("Effacer tous les souvenirs d'Atlas sur toi ?"))return;try{await api("/api/personal/delete",{all:true});await loadPersonal()}catch(e){dialogError(e)}});
$("personal-learn").addEventListener("click",async()=>{const b=$("personal-learn");b.disabled=true;$("personal-feedback").textContent="";try{const r=await api("/api/personal/learn",{model:$("model").value||"auto"});await loadPersonal();alert(r.added.length?"Nouveaux souvenirs :\n- "+r.added.join("\n- "):"Rien de nouveau à retenir dans les derniers échanges.")}catch(e){dialogError(e)}finally{b.disabled=false}});
$("personal-custom-save").addEventListener("click",async()=>{try{await api("/api/personal/config",{custom_style:$("personal-custom").value,style:"perso"});await loadPersonal();$("personal-feedback").textContent="Style personnalisé enregistré et choisi ✓"}catch(e){dialogError(e)}});
$("reply-style").addEventListener("change",async()=>{
  const v=$("reply-style").value;
  if(v==="perso"&&!(personal.data?.settings.custom_style)){await loadPersonal();$("personal-dialog").showModal();$("personal-custom").focus();$("reply-style").value=personal.data?.settings.style||"normal";return}
  try{await api("/api/personal/config",{style:v})}catch(e){popError(e)}
});
loadPersonal().catch(()=>{});
$("use-think").checked=localStorage.getItem("atlas-think")==="1";
$("use-think-auto").checked=localStorage.getItem("atlas-think-auto")!=="0";
$("use-think-auto").addEventListener("change",()=>localStorage.setItem("atlas-think-auto",$("use-think-auto").checked?"1":"0"));
$("use-think").addEventListener("change",()=>localStorage.setItem("atlas-think",$("use-think").checked?"1":"0"));
$("memory-open").addEventListener("click",openMemory);$("quick-memory").addEventListener("click",openMemory);
document.querySelectorAll("[data-close]").forEach(b=>b.addEventListener("click",()=>$(b.dataset.close).close()));
document.querySelectorAll("[data-prompt]").forEach(b=>b.addEventListener("click",()=>{$("prompt").value=b.dataset.prompt;if(b.dataset.persona)$("persona").value=b.dataset.persona;if(b.dataset.web){$("web-mode").value=b.dataset.web;updatePrivacy()}$("prompt").focus()}));
$("start-engine").addEventListener("click",async()=>{try{await api("/api/engine/start",{});await refreshStatus()}catch(e){dialogError(e)}});
$("pull-model").addEventListener("click",async()=>{try{await api("/api/engine/pull",{model:$("download-model").value});await refreshStatus()}catch(e){dialogError(e)}});
$("send").addEventListener("click",send);
$("stop").addEventListener("click",stopGeneration);
document.addEventListener("keydown",e=>{if(e.key==="Escape"&&state.busy&&!document.querySelector("dialog[open]")){e.preventDefault();stopGeneration()}});
// Recherche dans toutes les conversations (v0.9).
let searchTimer=null;
function renderSearch(results,q){
  const box=$("search-results");box.replaceChildren();
  if(!results.length){box.append(el("div","search-empty","Aucun résultat pour « "+q+" »."));return}
  for(const r of results){
    const b=button("",async()=>{try{clearSearch();await selectChat(r.chat);flashMessage(r.message)}catch(e){popError(e)}},"chat-entry search-hit");b.disabled=state.busy;
    b.append(el("strong","",r.title),el("small","",(r.role==="user"?"Toi : ":"Atlas : ")+r.snippet));b.title=r.title;box.append(b);
  }
}
function flashMessage(id){const n=document.querySelector('#message-list [data-id="'+Number(id)+'"]');if(n){n.scrollIntoView({block:"center"});n.classList.add("flash");setTimeout(()=>n.classList.remove("flash"),2200)}}
function clearSearch(){$("chat-search").value="";$("chat-search-clear").classList.add("hidden");$("search-results").classList.add("hidden");$("chat-list").classList.remove("hidden")}
$("chat-search").addEventListener("input",()=>{
  clearTimeout(searchTimer);const q=$("chat-search").value.trim();
  $("chat-search-clear").classList.toggle("hidden",!q);
  if(q.length<2){$("search-results").classList.add("hidden");$("chat-list").classList.remove("hidden");return}
  searchTimer=setTimeout(async()=>{try{const r=await api("/api/chats/search?q="+encodeURIComponent(q));if($("chat-search").value.trim()!==q)return;$("chat-list").classList.add("hidden");$("search-results").classList.remove("hidden");renderSearch(r,q)}catch(e){popError(e)}},250);
});
$("chat-search").addEventListener("keydown",e=>{if(e.key==="Escape"){e.stopPropagation();clearSearch()}});
$("chat-search-clear").addEventListener("click",clearSearch);
$("prompt").addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();send()}});
$("save-note").addEventListener("click",saveNote);$("cancel-edit").addEventListener("click",clearNote);
$("import-files").addEventListener("change",()=>importFiles().catch(dialogError));$("import-folder").addEventListener("change",()=>importFolder().catch(dialogError));
$("import-files-open").addEventListener("click",()=>$("import-files").click());$("import-folder-open").addEventListener("click",()=>$("import-folder").click());
$("import-stop").addEventListener("click",()=>{folderImport.stop=true;$("import-stop").disabled=true});
$("note-filter").addEventListener("input",renderNotes);
$("delete-chat").addEventListener("click",async()=>{if(!state.chat||!confirm("Supprimer définitivement cette conversation ?"))return;try{await api("/api/chats/delete",{id:state.chat});await loadChats();if(state.chats.length)await selectChat(state.chats[0].id);else await newChat()}catch(e){popError(e)}});
$("export").addEventListener("click",()=>{
  const text=state.messages.map(m=>"## "+(m.role==="user"?"Moi":"Atlas")+"\n\n"+m.content+((m.metadata?.sources||[]).length?"\n\nSources :\n"+m.metadata.sources.map(s=>"- "+s.title+" : "+s.url).join("\n"):"")).join("\n\n");
  saveFile("conversation-atlas.md",text);
});
function updatePrivacy(){
  optionsNow();
  if(!uncensored.on&&isOnline($("model").value)){
    $("privacy-label").textContent="IA en ligne gratuite : ta demande part sur Internet, sans tes souvenirs ni tes notes. Évite les données privées.";return;
  }
  $("privacy-label").textContent=$("web-mode").value==="off"?"Hors ligne : aucune recherche web.":$("web-mode").value==="auto"?"Internet automatique : le modèle peut envoyer une requête publique.":$("web-mode").value==="deep"?"Recherche approfondie : 3 à 5 recherches publiques, jusqu'à 12 pages lues, puis un rapport sourcé (plusieurs minutes).":"Internet forcé : requête publique et lecture de pages. Évite les secrets.";
}
$("web-mode").addEventListener("change",updatePrivacy);
// ----- v0.26.0 : « Retenir cette image » : la personne vérifie le texte, puis Atlas le garde dans la mémoire locale. -----
function rememberImage(msg,host){
  const open=button("Retenir cette image",()=>{
    if(host.querySelector(".image-memo"))return;
    const asked=state.messages[state.messages.indexOf(msg)-1],names=(asked?.metadata?.files||[]).filter(f=>f.kind==="Image").map(f=>f.name);
    const card=el("div","vision-card image-memo"),head=el("div","vision-head"),bar=el("div","button-row"),state_=el("p","vision-state");
    head.append(el("strong","","Ce qu'Atlas va retenir"),infoButton(INFOS.retenirimage,"ce bouton",card));
    const title=el("input"),text=el("textarea");title.type="text";title.maxLength=150;title.placeholder="Exemple : Facture EDF de janvier";title.title="Mets ici les mots que tu utiliseras dans tes questions";
    text.rows=7;text.value="Vu sur une image"+(names.length?" ("+names.join(", ")+")":"")+", le "+new Date().toLocaleDateString("fr-FR")+" :\n"+msg.content;
    text.title="Une IA peut mal lire une image : corrige ici ce qui est faux";
    const label=(name,input)=>{const l=el("label","field",name+" ");l.append(input);return l};
    state_.textContent="Vérifie les noms, les dates et les montants : Atlas les croira.";
    const save=button("Enregistrer",async()=>{
      if(!title.value.trim()||!text.value.trim()){state_.textContent="Écris un titre et un texte.";(title.value.trim()?text:title).focus();return}
      save.disabled=true;
      try{await api("/api/notes/add",{title:title.value.trim(),text:text.value.trim(),kind:"image"});await loadNotes();card.remove();open.textContent="Image retenue ✓";open.disabled=true;open.title="Tu peux la modifier ou la supprimer dans « Mémoire locale »"}
      catch(e){state_.textContent=e.message;save.disabled=false}
    },"primary");
    save.title="Garder ce texte sur ce PC, dans « Mémoire locale »";
    bar.append(save,button("Annuler",()=>card.remove(),"secondary"));
    card.append(head,state_,label("Titre",title),label("Texte",text),bar);host.append(card);title.focus();
  });
  open.title="Vérifier le texte lu sur l'image, puis le garder en mémoire. Sans ce clic, Atlas n'en retient rien";return open;
}

// ----- v0.25.0 : aucune IA installée ne voit l'image. Atlas propose le modèle de vision, puis reprend la question avec la même image. -----
const eyes={waiting:false,since:0,error:""};
function visionCard(msg){
  const offer=msg.metadata.vision_offer,card=el("div","vision-card");
  const head=el("div","vision-head"),bar=el("div","button-row");
  head.append(el("strong","","Permettre à Atlas de voir les images"),infoButton(INFOS.vision,"le modèle de vision",card));
  card.append(head,el("p","vision-state"),bar);
  bar.append(button("Installer ("+offer.size+")",()=>installVision(offer),"primary vision-install"),button("Regarder l'image",()=>lookAgain(msg),"primary vision-look"));
  card.querySelector(".vision-install").title="Télécharger "+offer.name+" sur ce PC. Gratuit, une seule fois ; l'image reste sur ton PC";
  card.querySelector(".vision-look").title="Reposer la même question, avec la même image, au modèle qui voit";
  card.dataset.model=offer.name;card.dataset.size=offer.size;drawVisionCard(card,state.status);return card;
}
function drawVisionCard(card,s){
  if(!s)return;
  const ready=s.models.includes(card.dataset.model),down=s.download.active,mine=down&&eyes.waiting;
  card.querySelector(".vision-state").textContent=ready?"Le modèle de vision est installé. Il sert seulement quand tu joins une image ; ton modèle habituel reprend ensuite.":
    mine?"Téléchargement : "+downloadLine(s.download)+". Tu peux continuer à discuter.":
    eyes.error?"L'installation n'a pas abouti. "+eyes.error:
    down?"Un autre téléchargement est en cours. Attends sa fin pour installer celui-ci.":
    card.dataset.model+" · "+card.dataset.size+" à télécharger une fois, gratuit. L'image reste sur ton PC.";
  const install=card.querySelector(".vision-install"),look=card.querySelector(".vision-look");
  install.classList.toggle("hidden",ready||mine);install.disabled=down;look.classList.toggle("hidden",!ready);look.disabled=!!state.busy;
}
function refreshVisionCards(s){
  if(eyes.waiting&&!s.download.active&&Date.now()-eyes.since>3000){eyes.waiting=false;eyes.error=/^Échec/.test(s.download.text)?s.download.text:""}
  for(const card of document.querySelectorAll(".vision-card"))drawVisionCard(card,s);
}
async function installVision(offer){
  // Le bouton annonce la taille et le modèle : ce clic est l'accord.
  try{await api("/api/vision/install",{confirm:true});eyes.waiting=true;eyes.since=Date.now();eyes.error="";await refreshStatus()}
  catch(e){eyes.error=e.message;if(state.status)refreshVisionCards(state.status)}
}
async function lookAgain(msg){
  const at=state.messages.indexOf(msg),asked=state.messages[at-1],files=asked?.metadata?.files?.length?asked.metadata.files:msg.metadata.files||[];
  if(state.busy||asked?.role!=="user")return;
  try{
    if(at===state.messages.length-1){   // rien après : la vraie réponse prend la place de cette proposition
      await api("/api/chats/truncate",{chat:state.chat,message:asked.id});
      state.messages=await api("/api/messages?id="+state.chat);renderMessages();
    }
    await sendMessage(stripAttach(asked.content),files);
  }catch(e){popError(e)}
}
// ----- v0.22.0 : niveaux du chat. « Normal » à chaque ouverture ; Atlas choisit la taille du modèle sans refus d'après le matériel. -----
const LEVEL_NAMES={normal:"Normal",libre:"Non censuré",extreme:"Extrême"};
function levelSet(level){
  uncensored.level=level;uncensored.on=level!=="normal";$("freedom").value=level;$("model").disabled=uncensored.on||!!state.busy;
  const box=document.querySelector(".composer");box.classList.toggle("uncensored",level==="libre");box.classList.toggle("extreme",level==="extreme");
  updatePrivacy();if(state.status)uncensoredView(state.status);
}
const sizeText=r=>r.label+", "+String(r.gb).replace(".",",")+" Go";
function uncensoredView(s){
  const u=s.uncensored;if(!u)return;
  if(uncensored.waiting&&!s.download.active&&Date.now()-uncensored.since>3000){
    const wanted=uncensored.waiting;uncensored.waiting="";
    if(/^Échec/.test(s.download.text)||!u.model)showNotice("Le modèle sans refus n'a pas pu être installé. "+s.download.text);
    else return levelSet(wanted);
  }
  if(uncensored.on&&!state.busy&&s.connected&&!u.model){showNotice("Retour au niveau « Normal » : aucun modèle sans refus installé ne convient à ce PC. Choisis de nouveau « Non censuré » pour installer la bonne taille.");return levelSet("normal")}
  const better=uncensored.on&&u.model&&!u.model.chosen&&u.model.name!==u.recommended.name&&!uncensored.waiting,shown=uncensored.waiting||uncensored.level;
  $("uncensored-bar").classList.toggle("hidden",!uncensored.on&&!uncensored.waiting);$("uncensored-bar").classList.toggle("extreme",shown==="extreme");
  $("uncensored-name").textContent=LEVEL_NAMES[shown];
  $("uncensored-text").textContent=uncensored.waiting?"Téléchargement : "+downloadLine(s.download)+". "+(uncensored.on?"La nouvelle taille servira dès la fin.":"Ce niveau s'activera à la fin. En attendant, le modèle habituel répond."):
    u.model?(u.model.name===u.stronger?.name?u.stronger.label.replace(" sans refus",""):u.model.chosen?u.model.name:"Qwen3 "+u.model.label)+" répond sans refus"+(uncensored.level==="extreme"?" et sans avertissement":"")+", sur ce PC. Vérifie ce qui est important.":"";
  $("uncensored-install").classList.toggle("hidden",!better);$("uncensored-install").disabled=s.download.active||!!state.busy;
  if(better)$("uncensored-install").textContent="Ce PC peut mieux : installer "+sizeText(u.recommended);
  // v0.71.0 : une IA plus forte, au choix ; la taille conseillée reste celle par défaut.
  const more=uncensored.on&&!uncensored.waiting&&!better&&u.model&&!u.model.chosen&&u.stronger;
  $("uncensored-stronger").classList.toggle("hidden",!more);$("uncensored-stronger").disabled=s.download.active||!!state.busy;
  if(more)$("uncensored-stronger").textContent=more.installed?"Utiliser "+more.label:"Plus forte : "+sizeText(more);
}
async function strongerPick(){
  const r=state.status.uncensored.stronger;if(!r)return;
  try{
    if(r.installed)return await useFree(r.name);
    if(!confirm("Télécharger "+sizeText(r)+" ?\n\n"+(r.warning?r.warning+"\n\n":"")+"Ton IA actuelle reste installée et continue de répondre. À la fin, appuie sur « Utiliser » dans ce bandeau pour changer. Tu reviens à l'ancienne dans « Mes IA installées »."))return;
    await api("/api/hub/install",{name:r.name,confirm:true,free:true});await refreshAfterDownload();
  }catch(e){popError(e)}
}
$("uncensored-stronger").addEventListener("click",strongerPick);
async function uncensoredInstall(level){
  const r=state.status.uncensored.recommended;
  if(!confirm("Télécharger le modèle sans refus adapté à ce PC : Qwen3 "+sizeText(r)+" ?\n\nIl peut se tromper davantage et ne te préviendra pas toujours d'un danger. Tu restes responsable de ce que tu en fais."))return;
  try{await api("/api/uncensored/install",{confirm:true});uncensored.waiting=level;uncensored.since=Date.now();await refreshStatus()}catch(e){popError(e)}
}
$("freedom").addEventListener("change",()=>chooseLevel($("freedom").value));
async function chooseLevel(want){
  const s=state.status;$("freedom").value=uncensored.level;
  if(want==="normal")return levelSet("normal");
  if(!s?.connected){showNotice("Le moteur local n'est pas démarré : ouvre « Diagnostics & modèles ».");return}
  if(uncensored.waiting){showNotice("Le téléchargement est en cours : le niveau choisi s'activera à la fin.");return}
  if(want==="extreme"&&!confirm("Passer au niveau « Extrême » ?\n\nAtlas répondra sans morale, sans avertissement et sans détour, y compris sur des sujets crus ou sombres. Ce niveau est réservé aux adultes. Les réponses peuvent être fausses, choquantes ou dangereuses à suivre.\n\nAtlas lui demande toujours de refuser : aider à causer un tort grave à quelqu'un et tout contenu sexuel impliquant un mineur."))return;
  if(s.uncensored.model)levelSet(want);else await uncensoredInstall(want);
}
$("uncensored-install").addEventListener("click",()=>uncensoredInstall(uncensored.level));
function renderMetrics(metrics={},benchmark={}){
  const m=metrics||{};
  $("metric-speed").textContent=m.tokens_per_sec??"—";
  $("metric-input").textContent=m.prompt_tokens_per_sec??"—";
  $("metric-duration").textContent=m.total_sec??"—";
  $("metric-model").textContent=m.model?"Dernière mesure : "+m.model+" · "+m.tokens+" tokens · chargement "+m.load_sec+" s":"Aucune génération mesurée.";
  if(benchmark?.model)$("benchmark-text").textContent="Dernier benchmark : "+benchmark.model+" · "+(benchmark.tokens_per_sec??"—")+" tokens/s · "+benchmark.total_sec+" s. Vitesse, pas score d'intelligence.";
}
$("hardware-refresh").addEventListener("click",async()=>{try{await api("/api/engine/hardware",{});await refreshStatus();loadGpu()}catch(e){dialogError(e)}});
$("benchmark").addEventListener("click",async()=>{
  state.benchmarkBusy=true;$("benchmark").disabled=true;$("benchmark-text").textContent="Mesure en cours…";
  try{const b=await api("/api/engine/benchmark",{model:$("model").value||"auto"});renderMetrics(b,b)}
  catch(e){$("benchmark-text").textContent=e.message}
  finally{state.benchmarkBusy=false;refreshStatus()}
});
const ops={studioId:null,runtimes:{},studioPolling:false,learningPolling:false,learningLoaded:false};
async function openStudio(){
  $("studio-dialog").showModal();
  const m=$("model");$("studio-online").classList.toggle("hidden",!isOnline(m.value));
  $("studio-online").textContent=isOnline(m.value)?"IA en ligne choisie dans le chat : "+m.selectedOptions[0].textContent+". Le cahier des charges, le code et les journaux de tests partiront sur Internet.":"";
  try{
    ops.runtimes=await api("/api/studio/runtimes");
    if(!$("studio-runtime").options.length)for(const [k,v] of Object.entries(ops.runtimes))$("studio-runtime").append(new Option(v.label,k));
    updateStudioImage();await loadJobs();
  }catch(e){dialogError(e)}
}
function updateStudioImage(){
  const r=ops.runtimes[$("studio-runtime").value];$("studio-image").textContent=r?"Image Docker locale requise : "+r.image:"";
  $("studio-libraries-row").classList.toggle("hidden",!r?.libraries);if(!r?.libraries)$("studio-libraries").checked=false;
}
$("studio-open").addEventListener("click",openStudio);$("quick-studio").addEventListener("click",openStudio);
$("studio-runtime").addEventListener("change",()=>{updateStudioImage();$("studio-diagnostic").textContent=""});
$("studio-check").addEventListener("click",async()=>{
  $("studio-diagnostic").textContent="Vérification en cours…";
  try{const r=await api("/api/studio/diagnostic?runtime="+encodeURIComponent($("studio-runtime").value));$("studio-diagnostic").textContent=r.message+(r.available?(r.images[$("studio-runtime").value]?" Image installée.":" Image absente : lance PREPARER_TESTS.bat."):"")}
  catch(e){$("studio-diagnostic").textContent=e.message}
});
async function loadJobs(prefer){
  const jobs=await api("/api/studio/jobs");const select=$("studio-jobs");const old=prefer||ops.studioId;select.replaceChildren();
  select.append(new Option("Choisir un projet",""));
  for(const j of jobs)select.append(new Option(j.state+" · "+j.runtime+" · "+j.spec.slice(0,65),j.id));
  ops.studioId=jobs.some(j=>j.id===old)?old:jobs[0]?.id||null;
  select.value=ops.studioId||"";await loadJob();
}
function renderJob(r){
  const target=$("studio-result");
  const stamp=JSON.stringify([r.id,r.state,r.online?.label,r.message,r.attempts?.length,r.events?.length,r.files]);
  if(ops.lastJobStamp===stamp)return;
  ops.lastJobStamp=stamp;target.replaceChildren();
  const status=el("div","status-line");status.append(el("strong","",r.state==="passed"?"Tests générés réussis":r.state==="failed"?"Tests échoués":r.state==="running"?"Projet en cours":r.state==="queued"?"En attente":r.state),el("span","pill"+(r.passed?"":" off"),r.model));target.append(status);
  if(r.online)target.append(el("p","meta","IA en ligne : "+r.online.label+" via "+r.online.provider));
  target.append(el("p","hint",r.message));if(r.resumed_from)target.append(el("p","hint","Reprise du projet "+r.resumed_from.slice(0,8)+" : tests figés conservés."));
  if(r.knowledge?.length)target.append(el("p","hint","Connaissances locales utilisées : "+r.knowledge.map(x=>x.title).join(" · ")));
  if(r.skills?.length)target.append(el("p","hint","Skills et agent utilisés : "+r.skills.map(x=>x.name).join(" · ")));
  if(r.pending_packages?.length){const p=el("p","hint","Bibliothèques en attente d'approbation : "+r.pending_packages.join(", ")+" ");p.append(button("Les approuver",async()=>{try{await api("/api/packages/approve",{runtime:r.runtime,names:r.pending_packages});await loadPackages();p.textContent="Approuvées. Relance le projet pour les utiliser."}catch(e){dialogError(e)}}));target.append(p)}
  if(r.experts?.length)target.append(el("p","hint","Experts : "+r.experts.map(x=>x.name+" "+(x.ok?"✓":"indisponible")).join(" · ")));
  for(const attempt of r.attempts||[]){
    const d=el("details","test-result");d.open=!attempt.passed||r.state==="passed";d.append(el("summary","","Essai "+attempt.number+" · "+(attempt.passed?"Réussi":"Échec")+" · "+attempt.seconds+" s"),el("pre","",attempt.log||attempt.reason||"Aucune sortie."));target.append(d);
  }
  if(r.events?.length){
    const events=el("details","test-result");events.append(el("summary","","Journal des étapes"));const list=el("ol");
    for(const ev of r.events)list.append(el("li","",ev.message));events.append(list);target.append(events);
  }
  const active=["queued","running"].includes(r.state);
  $("studio-cancel").disabled=!active;$("studio-export").disabled=active;$("studio-retry").disabled=!r.test_frozen||!["failed","error","cancelled","interrupted"].includes(r.state);
  $("studio-start").disabled=active;
  const files=$("studio-files");const old=files.value;const names=r.files||[];
  if(JSON.stringify([...files.options].map(o=>o.value).filter(Boolean))!==JSON.stringify(names)){
    files.replaceChildren(new Option("Choisir un fichier",""));
    for(const f of names)files.append(new Option(f,f));files.value=names.includes(old)?old:"";
    if(!files.value)$("studio-preview").textContent="Choisis un fichier pour l'afficher.";
  }
}
async function loadJob(){
  if(!ops.studioId){$("studio-result").textContent="Aucun projet.";return}
  if(ops.studioPolling)return;ops.studioPolling=true;
  const id=ops.studioId;
  try{const r=await api("/api/studio/job?id="+id);if(id===ops.studioId)renderJob(r)}
  catch(e){$("studio-result").textContent=e.message}
  finally{ops.studioPolling=false}
}
$("studio-jobs").addEventListener("change",()=>{ops.studioId=$("studio-jobs").value;ops.lastJobStamp=null;$("studio-files").replaceChildren();$("studio-preview").textContent="";loadJob()});
$("studio-refresh").addEventListener("click",()=>loadJobs().catch(dialogError));
$("studio-start").addEventListener("click",async()=>{
  const spec=$("studio-spec").value.trim();if(!spec){$("studio-diagnostic").textContent="Écris ton cahier des charges.";return}
  const remote=$("studio-experts").checked;
  const remoteReview=remote&&$("studio-remote-review").checked;
  if(remote&&!confirm(remoteReview?"Partager le cahier des charges, le code et les journaux des tests avec les nœuds inscrits ?":"Partager le cahier des charges avec les nœuds inscrits ?"))return;
  if(isOnline($("model").value)&&!confirm("Confier ce projet à l'IA en ligne choisie dans le chat ? Elle recevra le cahier des charges, le code et les journaux de tests."))return;
  $("studio-start").disabled=true;$("studio-diagnostic").textContent="Préparation…";
  try{
    const j=await api("/api/studio/start",{spec,runtime:$("studio-runtime").value,attempts:Number($("studio-attempts").value),model:$("model").value||"auto",remote,remote_review:remoteReview,source_override:$("studio-source").value,test_override:$("studio-tests").value,libraries:$("studio-libraries").checked});
    $("studio-diagnostic").textContent="Projet démarré.";await loadJobs(j.id);
  }catch(e){$("studio-diagnostic").textContent=e.message;$("studio-start").disabled=false}
});
$("studio-retry").addEventListener("click",async()=>{if(!confirm("Reprendre dans un nouveau projet avec les mêmes tests, sans modifier l'ancien ni envoyer son code aux autres PC ?"))return;try{const j=await api("/api/studio/retry",{id:ops.studioId,model:$("model").value||"auto",attempts:Number($("studio-attempts").value)});await loadJobs(j.id)}catch(e){dialogError(e)}});
$("studio-cancel").addEventListener("click",async()=>{try{await api("/api/studio/cancel",{id:ops.studioId});$("studio-diagnostic").textContent="Arrêt demandé. Une génération déjà lancée peut devoir se terminer."}catch(e){dialogError(e)}});
$("studio-files").addEventListener("change",async()=>{
  try{const name=$("studio-files").value;if(!name)return;$("studio-preview").textContent=(await api("/api/studio/file?id="+ops.studioId+"&name="+encodeURIComponent(name))).text}catch(e){$("studio-preview").textContent=e.message}
});
$("studio-export").addEventListener("click",async()=>{
  try{
    const r=await api("/api/studio/export?id="+ops.studioId);downloadBlob("atlas-projet-"+ops.studioId.slice(0,8)+".zip",b64ToBlob(r.base64),{bundle:true});
  }catch(e){dialogError(e)}
});
async function loadLearning(fill=false){
  if(ops.learningPolling&&!fill)return;ops.learningPolling=true;
  try{
    const r=await api("/api/learning");
    if(fill){
      $("learning-topics").value=r.topics.join("\n");$("learning-domains").value=r.domains.join("\n");$("learning-interval").value=r.interval_minutes;$("learning-pages").value=r.pages_per_cycle;$("learning-enabled").checked=r.enabled;$("learning-deep").checked=r.deep;$("learning-images").checked=r.images;$("learning-site-pages").value=r.pages_per_site;learningDeep();learningCounts();
    }
    const stopping=r.stopping||r.study.stopping,busy=r.running||r.study.running||r.study.totals.waiting>0,stop=$("learning-stop");
    stop.classList.toggle("hidden",!busy);stop.disabled=stopping;stop.textContent=stopping?"Arrêt en cours…":"Arrêter la lecture";
    $("learning-state").textContent=stopping?"Arrêt en cours":r.running?"Recherche des pages":r.study.totals.waiting?"Lecture en cours":r.enabled?"Activée":"Arrêtée";
    $("learning-state").classList.toggle("off",!r.enabled&&!busy);
    $("learning-run").disabled=r.running||r.deep&&busy;learningStudy(r);
    const a=r.last_result||{};if(a.time&&ops.lastLearningTime!==a.time){ops.lastLearningTime=a.time;loadNotes().catch(()=>{})}$("learning-result").textContent=a.deep?"Dernier cycle : "+siteCount(a.planned,"page à étudier","pages à étudier")+".":r.stored_sources+" sources automatiques enregistrées."+(a.time?" Dernier cycle : "+a.added+" nouvelles, "+a.updated+" actualisées, "+a.duplicate+" identiques.":"")+(a.collecte_sans_llm?" Collecte de texte sans LLM.":"");
    $("learning-next").textContent=r.enabled?"Prochain cycle prévu : "+new Date((r.last_run+r.interval_minutes*60)*1000).toLocaleString("fr-FR"):"Veille périodique inactive.";
    const errors=$("learning-errors");errors.replaceChildren();for(const e of a.errors||[])errors.append(el("p","",e));
    const hist=$("learning-history");hist.replaceChildren();
    if((r.history||[]).length){hist.append(el("strong","","Cycles récents"));for(const h of r.history.slice(-6).reverse())hist.append(el("p","",new Date(h.time*1000).toLocaleString("fr-FR")+" : "+(h.planned?siteCount(h.planned,"page à étudier","pages à étudier"):h.read+" pages lues, "+h.added+" nouvelles, "+h.updated+" actualisées")+(h.empty?", "+h.empty+" recherches sans résultat":"")+(h.errors?", "+h.errors+" erreurs":"")))}
  }catch(e){$("learning-result").textContent=e.message}
  finally{ops.learningPolling=false}
}
// ----- v0.41.0 : lecture approfondie -----
function learningDeep(){$("learning-deep-fields").classList.toggle("hidden",!$("learning-deep").checked)}
$("learning-deep").addEventListener("change",learningDeep);
function learningStudy(r){
  const s=r.study,t=s.totals,eyes=$("learning-eyes"),blind=r.deep&&r.images&&!s.eyes;
  $("learning-totals").textContent=t.pages?[siteCount(t.pages,"page apprise","pages apprises"),siteCount(t.pictures,"image comprise","images comprises"),siteCount(t.sheets,"fiche de savoir-faire","fiches de savoir-faire")].join(" · ")
    :r.deep?"Rien pour l'instant. Appuie sur « Apprendre maintenant ».":"La lecture approfondie est décochée : Atlas garde seulement le début des pages.";
  if(t.waiting&&s.behind)$("learning-totals").textContent+=" « Apprendre un site » passe avant : la suite viendra après.";
  eyes.classList.toggle("hidden",!blind);
  if(blind)eyes.replaceChildren("Aucune IA installée ne sait regarder une image : les schémas attendront. ",button("Installer une IA qui voit",()=>{$("learning-dialog").close();$("diag-open").click()},"link-inline"));
  siteCards($("learning-visits"),s);
}
$("learning-stop").addEventListener("click",async()=>{const b=$("learning-stop");b.disabled=true;b.textContent="Arrêt en cours…";try{await api("/api/learning/stop",{})}catch(e){dialogError(e)}await loadLearning()});
function learningWhole(){
  const seen=new Set();
  for(const x of $("learning-domains").value.split("\n")){try{const v=x.trim();if(v)seen.add(new URL(/^https?:/i.test(v)?v:"https://"+v).hostname)}catch{}}
  $("learning-whole-list").replaceChildren(...(seen.size?[...seen].map(host=>{const row=el("div","learning-whole-row");
    row.append(el("span","",host),button("Lire ce site en entier",()=>{$("learning-dialog").close();openSite("https://"+host+"/")},"secondary"));return row}):[el("p","hint","Ajoute d'abord un site à ta liste.")]));
}
$("learning-whole").addEventListener("toggle",()=>{if($("learning-whole").open)learningWhole()});
$("learning-domains").addEventListener("input",()=>{if($("learning-whole").open)learningWhole()});
$("learning-open").addEventListener("click",()=>{$("learning-dialog").showModal();loadLearning(true)});
$("learning-save").addEventListener("click",async()=>{
  try{
    const list=id=>$(id).value.split("\n").map(x=>x.trim()).filter(Boolean);
    await api("/api/learning/config",{topics:list("learning-topics"),domains:list("learning-domains"),interval_minutes:Number($("learning-interval").value),pages_per_cycle:Number($("learning-pages").value),deep:$("learning-deep").checked,images:$("learning-images").checked,pages_per_site:Number($("learning-site-pages").value),enabled:$("learning-enabled").checked});
    await loadLearning(true);await loadNotes();
  }catch(e){dialogError(e)}
});
function learningCounts(){const n=id=>$(id).value.split("\n").filter(x=>x.trim()).length;$("learning-counts").textContent="("+n("learning-topics")+" thèmes, "+n("learning-domains")+" domaines)"}
$("ai-pack-fill").addEventListener("click",()=>{const merge=(id,items)=>{$(id).value=[...new Set([...$(id).value.split("\n").map(x=>x.trim()).filter(Boolean),...items])].join("\n")};merge("learning-topics",["Mathématiques pour apprentissage automatique","Réseaux neuronaux et optimisation","Apprentissage continu et évaluations indépendantes","Transformers attention et modèles de langage","Architecture MoE et routage des experts","Entraînement distribué et efficacité énergétique","Programmation Python et PyTorch","Recherche documentaire et mémoire associative"]);merge("learning-domains",["docs.python.org","docs.pytorch.org","huggingface.co","ocw.mit.edu","scikit-learn.org","numpy.org","openstax.org","d2l.ai"]);learningCounts();if($("learning-whole").open)learningWhole()});
$("learning-topics").addEventListener("input",learningCounts);$("learning-domains").addEventListener("input",learningCounts);
$("learning-test").addEventListener("click",async()=>{
  const out=$("learning-test-result");out.textContent="Recherche d'essai en cours…";$("learning-test").disabled=true;
  try{
    const list=id=>$(id).value.split("\n").map(x=>x.trim()).filter(Boolean);
    const r=await api("/api/learning/test",{topics:list("learning-topics"),domains:list("learning-domains"),interval_minutes:Number($("learning-interval").value),pages_per_cycle:Number($("learning-pages").value)});
    out.replaceChildren(el("strong","","Essai avec le thème « "+r.topic+" » sur les "+r.rows.length+" premiers domaines"));
    for(const row of r.rows){const p=el("p","",(row.ok?"✓ ":"✗ ")+row.domain+" : "+row.message);out.append(p);for(const x of row.results){const u=safeURL(x.url);if(u){const a=el("a","",x.title||u);a.href=u;a.target="_blank";a.rel="noopener";out.append(el("br"),a)}}}
  }catch(e){out.textContent=e.message}
  finally{$("learning-test").disabled=false}
});
$("learning-run").addEventListener("click",async()=>{try{await api("/api/learning/run",{});await loadLearning()}catch(e){dialogError(e)}});
async function loadNodes(probe=false){
  const list=$("node-list");if(probe)list.textContent="Vérification des connexions…";
  try{
    const nodes=await api(probe?"/api/cluster/health":"/api/cluster");list.replaceChildren();
    if(!nodes.length)list.append(el("p","hint","Aucune machine inscrite à la main."));
    for(const n of nodes){
      const row=el("div","note-item node-row");const txt=el("div");
      txt.append(el("strong","",n.name),el("small","",n.url));
      if(n.online!==undefined){
        txt.append(el("small","",n.online?(n.connected?"Connecté · "+(n.hardware?.ram||"?")+" Go RAM · "+(n.models||[]).join(", "):"Nœud joignable, moteur arrêté"):"Hors ligne : "+n.error));
        if(n.online&&n.hardware?.gpu?.length)txt.append(el("small","",n.hardware.gpu.map(g=>g.name+" · "+g.vram+" Go VRAM").join(" / ")));
        if(n.metrics?.tokens_per_sec!=null)txt.append(el("small","",n.metrics.tokens_per_sec+" tokens/s (dernière génération)"));
        if(n.online)txt.append(el("small","",n.capacity?"Prête à aider":n.busy?"Occupée : elle ne recevra pas de demande":"Ne peut pas aider en ce moment"));
      }
      const del=button("Retirer",async()=>{if(!confirm("Retirer ce PC de confiance ?"))return;try{await api("/api/cluster/delete",{key:n.key});loadNodes()}catch(e){dialogError(e)}});
      const on=onSwitch(n.enabled!==false,"Désactivée, elle reste inscrite mais ne reçoit plus rien",async v=>{try{await api("/api/cluster/enable",{key:n.key,on:v})}catch(e){dialogError(e)}loadNodes()});
      row.append(txt,on,del);list.append(row);
    }
  }catch(e){list.textContent=e.message}
}
$("cluster-open").addEventListener("click",()=>{$("cluster-dialog").showModal();loadNodes();document.dispatchEvent(new Event("pc-list"))});
$("node-refresh").addEventListener("click",()=>loadNodes(true));
$("node-add").addEventListener("click",async()=>{
  $("node-add").disabled=true;$("node-feedback").textContent="Vérification du certificat et de l'identité…";
  try{
    const r=await api("/api/cluster/add",{name:$("node-name").value,url:$("node-url").value,id:$("node-id").value,token:$("node-secret").value,fingerprint:$("node-fingerprint").value});
    $("node-feedback").textContent="Nœud inscrit : "+r.name;$("node-secret").value="";await loadNodes(true);
  }catch(e){$("node-feedback").textContent=e.message}
  finally{$("node-add").disabled=false}
});
setInterval(()=>{
  if($("studio-dialog").open)loadJob();
  if($("learning-dialog").open)loadLearning();
},2000);
const brainState={loading:false,variants:null,evolution:null,lastRevisionStamp:"",lastFeedbackStamp:"",logId:null};
async function openBrain(){
  if(!$("brain-dialog").open)$("brain-dialog").showModal();
  await refreshBrain(true);await loadFeedback();await loadMemoryTraining(false,true);
}
$("brain-open").addEventListener("click",()=>openBrain().catch(dialogError));
$("quick-brain").addEventListener("click",()=>openBrain().catch(dialogError));
async function refreshBrain(fill=false){
  if(brainState.loading)return;brainState.loading=true;
  try{
    const [b,e]=await Promise.all([api("/api/brain"),api("/api/evolution")]);
    brainState.variants=b;brainState.evolution=e;
    const suggested=b.variants[b.recommended];$("brain-kind").textContent=suggested.moe?"MoE recommandé":"Dense recommandé";
    $("brain-recommended").textContent="Profil automatique : "+suggested.alias+" · téléchargement environ "+suggested.gb+" Go.";
    const variantSel=$("brain-variant");const trainSel=$("evolution-base");
    if(variantSel.options.length===1){
      for(const [k,v] of Object.entries(b.variants)){
        variantSel.append(new Option(v.alias+" — "+(v.moe?"MoE":"dense")+" ("+v.gb+" Go)",k));
        trainSel.append(new Option(v.repo,k));
      }
    }
    const variantList=$("brain-variants");variantList.replaceChildren();
    for(const [k,v] of Object.entries(b.variants)){
      const row=el("div","brain-row");const txt=el("div");txt.append(el("strong","",v.alias),el("small","",(v.moe?("MoE "+(v.params_b||30)+"B / ~"+(v.active_b||3)+"B actifs"):"Dense")+" · "+v.gb+" Go · "+(v.fit?"compatible estimé":"budget mémoire insuffisant")));row.append(txt,el("span","pill"+(v.installed&&v.verified?"":" off"),v.installed?(v.verified?"Vérifié":"Non vérifié"):"Non installé"));variantList.append(row);
    }
    $("brain-progress").value=b.download.progress;$("brain-download").textContent=b.download.text||"Choisis une variante.";
    $("brain-install").disabled=b.download.active||!!e.running;
    const n=e.stats;$("experience-total").textContent=n.total+" exemples";$("experience-train").textContent=n.train;$("experience-valid").textContent=n.valid;$("experience-ready").textContent=n.ready?"Oui":"Non";
    $("neural-status").textContent=e.running?"En cours":e.config.enabled?"Automatique":"Arrêtée";
    $("neural-status").classList.toggle("off",!e.running&&!e.config.enabled);
    $("neural-profile").textContent=(e.recommended?"Profil neuronal : "+b.variants[e.recommended].repo+". ":"")+ (e.profile.eligible?"Matériel estimé compatible.":e.profile.reasons.join(" "))+" · "+e.disk_free+" Go disque libres.";
    $("neural-runtime").textContent=(e.runtime_installed?"Environnement Python neuronal présent. ":"Environnement neuronal non installé. ")+(e.recommended&&e.prepared[e.recommended]?"Checkpoint préparé.":"Checkpoint à préparer.")+(e.ac_power===false?" · Batterie : entraînement suspendu.":"");
    if(fill){
      trainSel.value=e.config.base;$("evolution-min").value=e.config.min_new;$("evolution-hours").value=e.config.interval_hours;$("evolution-steps").value=e.config.steps;$("evolution-examples").value=e.config.max_examples;$("evolution-gain").value=e.config.min_gain;
      $("evolution-enabled").checked=e.config.enabled;$("evolution-activate").checked=e.config.auto_activate;$("evolution-projects").checked=e.config.learn_projects;
    }
    $("evolution-run-message").textContent=e.message;
    $("evolution-start").disabled=!!e.running||!e.runtime_installed||!n.ready||!e.recommended||!e.prepared[e.recommended]||!e.profile.eligible;
    $("evolution-stop").disabled=!e.running;$("evolution-save").disabled=!!e.running;
    $("evolution-active-model").textContent=e.active?(e.active.trial?"À l'essai jusqu'à la fermeture d'Atlas : ":"Active : ")+e.active.name+" · gain de perte "+e.active.evaluation.gain_pct+" %":"Aucune adaptation active : modèle de base Atlas.";
    $("evolution-reset").disabled=!!e.running||!e.active;
    renderRevisions(e);
    if(brainState.logId&&(e.running===brainState.logId||fill))await renderEvolutionLog(brainState.logId);
  }catch(err){$("brain-download").textContent=err.message}
  finally{brainState.loading=false}
}
$("brain-install").addEventListener("click",async()=>{
  if(!confirm("Installer le modèle local sélectionné ? Les poids peuvent occuper plusieurs gigaoctets."))return;
  $("brain-install").disabled=true;
  try{await api("/api/brain/install",{base:$("brain-variant").value,force:$("brain-force").checked});await refreshBrain();await refreshStatus()}
  catch(e){$("brain-download").textContent=e.message;$("brain-install").disabled=false}
});
async function loadFeedback(){
  const target=$("feedback-list");
  try{
    const rows=await api("/api/evolution/feedback");
    target.replaceChildren();
    if(!rows.length)target.append(el("p","hint","Aucune correction validée."));
    for(const r of rows.slice().sort((a,b)=>b.updated-a.updated)){
      const item=el("div","brain-row");const txt=el("div");txt.append(el("strong","",r.question.slice(0,100)),el("small","",r.split==="train"?"Entraînement":"Validation réservée"));
      const bar=el("div","revision-actions");
      bar.append(button("Modifier",()=>{$("feedback-question").value=r.question;$("feedback-answer").value=r.answer;$("feedback-answer").focus()}),
        button("Supprimer",async()=>{if(confirm("Supprimer cet exemple du jeu de données et de sa note ? Les adaptations précédentes ne sont pas désapprises.")){try{await api("/api/evolution/feedback/delete",{key:r.key});await loadFeedback();await loadNotes();await refreshBrain()}catch(e){dialogError(e)}}}));
      txt.append(bar);item.append(txt);target.append(item);
    }
  }catch(e){target.textContent=e.message}
}
$("feedback-add").addEventListener("click",async()=>{
  if(!confirm("As-tu vérifié cette réponse ? Elle sera utilisée comme connaissance et comme exemple d'entraînement/validation."))return;
  try{
    const r=await api("/api/evolution/feedback/add",{question:$("feedback-question").value,answer:$("feedback-answer").value});
    $("feedback-message").textContent="Correction enregistrée dans "+(r.split==="train"?"l'entraînement":"la validation réservée")+".";
    $("feedback-question").value="";$("feedback-answer").value="";await loadFeedback();await loadNotes();await refreshBrain();
  }catch(e){$("feedback-message").textContent=e.message}
});
$("neural-probe").addEventListener("click",async()=>{
  $("neural-probe").disabled=true;$("neural-probe-result").textContent="Vérification en cours…";
  try{
    const r=await api("/api/evolution/probe",{});$("neural-probe-result").textContent=r.message+(r.gpu?.length?" "+r.gpu.map(g=>g.name+" · "+g.free+" Go disponibles").join(" / "):"");
  }catch(e){$("neural-probe-result").textContent=e.message}finally{$("neural-probe").disabled=false}
});
$("evolution-save").addEventListener("click",async()=>{
  if($("evolution-enabled").checked&&!confirm("Autoriser l'entraînement local automatique ? Il peut utiliser intensivement le GPU et le disque, quand Atlas est inactif."))return;
  try{
    await api("/api/evolution/config",{base:$("evolution-base").value,min_new:Number($("evolution-min").value),interval_hours:Number($("evolution-hours").value),steps:Number($("evolution-steps").value),max_examples:Number($("evolution-examples").value),min_gain:Number($("evolution-gain").value),enabled:$("evolution-enabled").checked,auto_activate:$("evolution-activate").checked,learn_projects:$("evolution-projects").checked});
    await refreshBrain(true);
  }catch(e){$("evolution-run-message").textContent=e.message}
});
$("evolution-start").addEventListener("click",async()=>{
  if(!confirm("Lancer maintenant un entraînement local avec tes exemples approuvés ?"))return;
  $("evolution-start").disabled=true;
  try{const r=await api("/api/evolution/run",{});brainState.logId=r.id;await refreshBrain()}catch(e){$("evolution-run-message").textContent=e.message;$("evolution-start").disabled=false}
});
$("evolution-stop").addEventListener("click",async()=>{try{await api("/api/evolution/cancel",{});await refreshBrain()}catch(e){dialogError(e)}});
async function renderEvolutionLog(id){
  try{let r=await api("/api/evolution/log?id="+id);$("evolution-log").textContent=r.text||"Aucune sortie pour le moment."}
  catch(e){$("evolution-log").textContent=e.message}
}
const REVISION={queued:"En attente",running:"En cours",accepted:"Acceptée",rejected:"Refusée",cancelled:"Arrêtée",interrupted:"Interrompue",error:"Échec"};
function renderRevisions(e){
  const stamp=JSON.stringify([e.active?.id,e.running,e.revisions.map(x=>[x.id,x.state,x.message])]);
  if(stamp===brainState.lastRevisionStamp)return;brainState.lastRevisionStamp=stamp;
  const target=$("evolution-versions");target.replaceChildren();
  if(!e.revisions.length)target.append(el("p","hint","Aucun entraînement effectué."));
  for(const r of e.revisions){
    const row=el("div","brain-row");const txt=el("div");
    txt.append(el("strong","",r.base+" · "+r.id.slice(0,8)),el("small","",new Date(r.created*1000).toLocaleString("fr-FR")+" · "+r.message));
    const d=r.evaluation?.decision;
    if(d){
      txt.append(el("small","", "Perte avant : "+r.evaluation.baseline.loss.toFixed(4)+" · après : "+r.evaluation.candidate.loss.toFixed(4)+" · gain "+d.gain_pct+" %"));
      txt.append(el("small","", "Régression : "+d.baseline_tests+"/"+d.total_tests+" avant → "+d.candidate_tests+"/"+d.total_tests+" après"));
      const near=[r.evaluation.baseline.proche,r.evaluation.candidate.proche];
      if(near[0]!=null)txt.append(el("small","","Réponses proches de celles attendues : "+Math.round(near[0]*100)+" % avant, "+Math.round(near[1]*100)+" % après"));
      if(d.reasons.length)txt.append(el("small","",d.reasons.join(" ")));
    }
    const bar=el("div","revision-actions");
    bar.append(button("Journal",()=>{brainState.logId=r.id;renderEvolutionLog(r.id)}));
    if(r.state==="accepted"&&e.active?.id!==r.id&&!e.running)bar.append(button("Activer",async()=>{if(confirm("Activer cette version évaluée ?")){try{await api("/api/evolution/activate",{id:r.id});await refreshBrain();await refreshStatus()}catch(e){dialogError(e)}}}));
    if(r.state==="rejected"&&!e.running){
      const trying=e.active?.id===r.id;
      bar.append(button(trying?"Arrêter l'essai":"Essayer quand même",async()=>{
        if(!trying&&!confirm("Cette version a été refusée par l'évaluation : elle peut répondre moins bien. L'essayer jusqu'à la fermeture d'Atlas ?"))return;
        try{await api("/api/evolution/try",{id:trying?null:r.id});await refreshBrain();await refreshStatus()}catch(e){dialogError(e)}}));
    }
    txt.append(bar);row.append(txt,el("span","pill"+(r.state==="accepted"?"":" off"),e.active?.id===r.id?(e.active.trial?"À l'essai":"Active"):REVISION[r.state]||r.state));target.append(row);
  }
}
// v0.10.0 : entraîner avec ma mémoire (aperçu, sélection, machine, lancement)
const mtState={data:null,remote:false,stamp:""};
function mtSelection(){
  const d=mtState.data;if(!d)return null;
  const sel={sources:{},exclude_notes:[...d.preview.selection.exclude_notes],exclude_facts:[...d.preview.selection.exclude_facts]};
  for(const box of $("mt-sources").querySelectorAll("input"))sel.sources[box.dataset.source]=box.checked;
  return sel;
}
async function mtSave(sel){
  try{await api("/api/memory-training/config",{selection:sel,target:$("mt-target").value});await loadMemoryTraining(mtState.remote,true)}
  catch(e){$("mt-message").textContent=e.message}
}
function mtRender(d,force){
  const p=d.preview;const stamp=JSON.stringify([p.digest,p.selection,d.targets.map(t=>[t.id,t.eligible,t.label]),d.target,d.prepare.active]);
  $("mt-total").textContent=p.total+(p.total>1?" exemples":" exemple");$("mt-total").classList.toggle("off",!p.ready);
  $("mt-ready").textContent=p.ready?("Prêt : "+p.train+" exemples d'entraînement et "+p.valid+" de validation."+(p.excluded.secret?" "+p.excluded.secret+" passage(s) écarté(s) car ils ressemblent à un secret.":"")):p.reasons.join(" ");
  $("mt-message").textContent=d.prepare.active?("Préparation des poids : "+(d.prepare.last||"téléchargement…")):(d.message&&d.message!=="Entraînement désactivé."?d.message:"");
  $("mt-run").disabled=!!d.running||!p.ready||!!d.prepare.active;
  $("mt-prepare").disabled=!!d.prepare.active||!!d.prepare.prepared.mini;
  $("mt-prepare").textContent=d.prepare.prepared.mini?"Poids « mini » prêts":"Préparer les poids « mini » (environ 4 Go)";
  if(stamp===mtState.stamp&&!force)return;mtState.stamp=stamp;
  const src=$("mt-sources");src.replaceChildren();
  for(const [k,v] of Object.entries(p.sources)){
    const l=el("label");const box=el("input");box.type="checkbox";box.checked=v.enabled;box.dataset.source=k;
    box.addEventListener("change",()=>mtSave(mtSelection()));l.append(box,document.createTextNode(v.label+" ("+v.examples+")"));src.append(l);
  }
  const items=$("mt-items");items.replaceChildren();
  if(!p.items.length)items.append(el("p","hint","Aucun souvenir ni note pour l'instant."));
  for(const it of p.items){
    const l=el("label","mt-item");const box=el("input");box.type="checkbox";box.checked=!it.excluded;box.disabled=!p.sources[it.source]?.enabled;
    box.addEventListener("change",()=>{const sel=mtSelection();const key=it.source==="souvenirs"?"exclude_facts":"exclude_notes";
      sel[key]=box.checked?sel[key].filter(x=>x!==it.id):[...sel[key],it.id];mtSave(sel)});
    l.append(box,document.createTextNode(it.title),el("small","",p.sources[it.source].label+" · "+it.examples+" exercice"+(it.examples>1?"s":"")));items.append(l);
  }
  const sel=$("mt-target");const current=d.target;sel.replaceChildren(new Option("Automatique : la meilleure machine disponible","auto"));
  for(const t of d.targets)sel.append(new Option(t.label+(t.eligible?"":" (indisponible)"),t.id));
  if([...sel.options].some(o=>o.value===current))sel.value=current;
  const list=$("mt-targets");list.replaceChildren();
  for(const t of d.targets){
    const row=el("div","brain-row");const txt=el("div");txt.append(el("strong","",t.label));
    if(!t.eligible&&t.reasons.length)txt.append(el("small","",t.reasons.join(" ")));
    row.append(txt,el("span","pill"+(t.eligible?"":" off"),t.eligible?"Disponible":"Indisponible"));list.append(row);
  }
  if(!mtState.remote)list.append(el("p","hint","Clique sur « Chercher les machines connectées » pour vérifier tes autres PC."));
}
async function loadMemoryTraining(remote=false,force=false){
  try{const d=await api("/api/memory-training"+(remote?"?remote=1":""));
    if(!remote&&mtState.remote&&mtState.data){const kept=mtState.data.targets.filter(t=>t.id.startsWith("remote:"));d.targets.splice(1,0,...kept)}
    mtState.data=d;if(remote)mtState.remote=true;mtRender(d,force)}
  catch(e){$("mt-message").textContent=e.message}
}
$("mt-target").addEventListener("change",()=>mtSave(mtSelection()));
$("mt-scan").addEventListener("click",async()=>{$("mt-scan").disabled=true;$("mt-message").textContent="Recherche des machines connectées…";await loadMemoryTraining(true,true);$("mt-scan").disabled=false});
$("mt-run").addEventListener("click",async()=>{
  if(!confirm("Entraîner Atlas avec ta mémoire ? Selon la machine, cela peut prendre de quelques minutes à plusieurs heures. Le modèle actuel reste en place si le résultat est moins bon."))return;
  $("mt-run").disabled=true;
  try{const r=await api("/api/memory-training/run",{target:$("mt-target").value});$("mt-message").textContent=(r.target?r.target+" : ":"")+r.message;if(r.id)brainState.logId=r.id;await refreshBrain(true)}
  catch(e){$("mt-message").textContent=e.message;$("mt-run").disabled=false}
});
$("mt-prepare").addEventListener("click",async()=>{
  if(!confirm("Télécharger les poids complets Qwen3 1,7B (environ 4 Go) depuis Hugging Face ? Ils servent à entraîner sur processeur ou sur une petite carte."))return;
  try{await api("/api/memory-training/prepare",{base:"mini"});await loadMemoryTraining(mtState.remote,true)}catch(e){$("mt-message").textContent=e.message}
});
$("mt-install").addEventListener("click",async()=>{
  if(!confirm("Installer ou réparer PyTorch et les modules d'entraînement (plusieurs centaines de Mo) ?"))return;
  try{await api("/api/diagnostic/repair",{ids:["neural"]});$("mt-message").textContent="Installation lancée : suis-la dans Diagnostic."}catch(e){$("mt-message").textContent=e.message}
});
$("evolution-reset").addEventListener("click",async()=>{if(!confirm("Revenir au modèle Atlas de base ? Les adaptations sont conservées."))return;try{await api("/api/evolution/activate",{id:null});await refreshBrain();await refreshStatus()}catch(e){dialogError(e)}});
$("evolution-refresh").addEventListener("click",()=>refreshBrain(true));
setInterval(()=>{if($("brain-dialog").open)refreshBrain()},3000);
setInterval(()=>{if($("brain-dialog").open)loadMemoryTraining(false)},6000);
(async()=>{
  try{await Promise.all([loadChats(),loadNotes(),refreshStatus()]);if(state.chats.length)await selectChat(state.chats[0].id);else await newChat()}catch(e){popError(e)}
  setInterval(refreshStatus,2500);
})();

// Valeur zéro : automatique. Le curseur et le champ numérique restent synchronisés.
function syncResourceSliders(hw,l){
  const specs={cpu:[Math.max(1,hw.cores||1),1],ram:[Math.max(1,Math.ceil(hw.ram||0)),.5],
    vram:[Math.max(0,...[...(hw.gpu||[]),...(hw.gpu_other||[])].map(g=>g.vram||0)),.5],disk:[Math.max(100,Math.ceil(l.disk_gib||0)),1]};
  for(const [key,[max,step]] of Object.entries(specs)){
    const input=$("limit-"+key),slider=$("limit-"+key+"-slider");
    slider.max=Math.max(max,Number(input.value)||0);slider.step=step;slider.value=input.value;
    slider.disabled=key==="vram"&&max===0;
    slider.title=slider.disabled?"Aucune VRAM dédiée détectée":key==="disk"?"0 = aucun budget de poids sur disque":"0 = automatique";
    slider.oninput=()=>{input.value=slider.value;slider.setAttribute("aria-valuetext",Number(slider.value)===0?(key==="disk"?"Aucun budget disque":"Automatique"):slider.value)};
    input.oninput=()=>{let v=Number(input.value);if(Number.isFinite(v)&&v>=0){slider.max=Math.max(max,v);slider.value=v}};
  }
}
async function reloadManaged(fill=false){
  try{
    const r=await api("/api/managed"),c=r.config,s=r.status;
    if(fill){
      const h=await api("/api/resources"),l=h.limits;$("backend-port").value=h.backend?.port||0;$("backend-profile").value=h.backend?.profile||"generic";$("backend-ctx").value=h.backend?.ctx||4096;$("backend-predict").value=h.backend?.predict||1024;$("backend-effort").value=h.backend?.effort||"low";$("backend-vision").value=h.backend?.vision||"auto";updateBackendProfile();
      const d=$("limit-device");d.replaceChildren(new Option("Automatique","auto"),new Option("CPU","cpu"));
      for(const g of h.hardware.gpu||[])d.append(new Option(g.name+" (CUDA "+g.index+")","cuda:"+g.index));
      if(![...d.options].some(o=>o.value===l.device))d.append(new Option(l.device,l.device));
      d.value=l.device;$("limit-role").value=l.role||"layers";$("limit-cpu").value=l.cpu_threads;$("limit-ram").value=l.ram_gib;$("limit-vram").value=l.vram_gib;$("limit-disk").value=l.disk_gib;
      syncResourceSliders(h.hardware,l);
      $("limit-offload").checked=l.offload;$("limit-root").value=l.model_root;
      $("managed-hardware").textContent=h.hardware.cores+" threads logiques · "+h.hardware.ram_free+" / "+h.hardware.ram+" Gio RAM libre · "+(h.hardware.gpu||[]).map(g=>g.name+" "+g.free+"/"+g.vram+" Gio VRAM").join(", ");
      $("managed-train").checked=c.auto_train;$("managed-activate").checked=c.auto_activate;$("managed-idle").value=c.idle_minutes;$("managed-hours").value=c.interval_hours;$("managed-new").value=c.min_new;$("managed-steps").value=c.steps;
    }
    $("managed-state").textContent=s.training?"Entraînement":s.ready?"Prêt":"En attente";
    $("managed-message").textContent=(s.message||"Coordinateur non démarré.")+(s.expert_count?" · "+s.expert_count+" experts déportés":"");
    const list=$("managed-nodes");list.replaceChildren();
    for(const n of s.nodes||[])list.append(el("p","hint",n.name+" · "+(n.online?n.device+" · "+(n.role==="experts"?"experts · ":"")+n.free_gib.toFixed(1)+" Gio":n.error)));
    $("managed-plan").textContent=(s.stages||[]).map(p=>p.name+" : couches "+p.start+"–"+(p.end-1)+" · "+p.weight_gib+" Gio · "+(p.offload?"disque":p.device)).join("\n")||"Aucun plan actif.";
    $("managed-evaluation").textContent=s.evaluation?(s.evaluation.accepted?"Dernier candidat accepté":"Dernier candidat refusé")+" · gain de perte "+(s.evaluation.gain_pct??"non mesuré")+" %":"Aucun cycle neuronal distribué terminé.";
  }catch(e){$("managed-message").textContent=e.message}
}
$("managed-open").onclick=()=>{$("managed-dialog").showModal();reloadManaged(true)};
$("limits-save").onclick=async()=>{try{await api("/api/resources/config",{device:$("limit-device").value,role:$("limit-role").value,cpu_threads:Number($("limit-cpu").value),ram_gib:Number($("limit-ram").value),vram_gib:Number($("limit-vram").value),disk_gib:Number($("limit-disk").value),offload:$("limit-offload").checked,model_root:$("limit-root").value});alert("Ressources enregistrées. Redémarre le nœud de ce PC.");await reloadManaged(true)}catch(e){dialogError(e)}};
$("managed-save").onclick=async()=>{try{if($("managed-train").checked&&!confirm("Autoriser l'envoi des activations et gradients de tes corrections validées uniquement aux PC inscrits ?"))return;await api("/api/managed/config",{auto_train:$("managed-train").checked,auto_activate:$("managed-activate").checked,idle_minutes:Number($("managed-idle").value),interval_hours:Number($("managed-hours").value),min_new:Number($("managed-new").value),steps:Number($("managed-steps").value)});await reloadManaged(true)}catch(e){dialogError(e)}};

// v0.65 : mêmes composants graphiques qu'Atlas, suivi par support et dans la conversation.
let vaultBusy=false, vaultSeen=false, vaultDismissed=false, vaultPreviousRunning=false;
function vaultBytes(n){if(n==null)return "—";const units=["o","Kio","Mio","Gio","Tio"];let i=0;while(n>=1024&&i<units.length-1){n/=1024;i++}return n.toLocaleString("fr-FR",{maximumFractionDigits:i?1:0})+" "+units[i]}
async function chooseVaultFolder(input,btn){
  btn.disabled=true;try{const r=await plus("outils/dossier",{});if(r.path)input.value=r.path}catch(e){dialogError(e)}finally{btn.disabled=false}
}
function vaultExtra(row={}){
  const card=el("div","panel"),title=el("div","panel-heading"),kind=document.createElement("select"),path=document.createElement("input"),budget=document.createElement("input");
  kind.append(new Option("Disque dur / SSD local","local"),new Option("NAS Synology / partage réseau monté","nas"));kind.value=row.location_kind||"local";kind.dataset.field="location_kind";
  path.value=row.directory||"";path.placeholder="Chemin absolu du disque ou du NAS";path.dataset.field="directory";
  budget.type="number";budget.min="1";budget.max="100000";budget.value=row.budget_gib||100;budget.dataset.field="budget_gib";
  const pick=button("Parcourir",()=>chooseVaultFolder(path,pick),"secondary");pick.type="button";
  const remove=button("Retirer de la liste",()=>{card.remove();$("vault-add").disabled=$("vault-extra-list").children.length>=7},"secondary");remove.type="button";remove.title="Ne supprime pas les archives déjà écrites";
  title.append(el("strong","","Destination supplémentaire"),remove);
  const field=(label,control)=>{const l=el("label","field",label);l.append(control);return l};
  const line=el("span","path-row");line.append(path,pick);
  card.append(title,field("Support",kind),field("Dossier existant (chemin absolu)",line),field("Quota (Gio)",budget));$("vault-extra-list").append(card);
  $("vault-add").disabled=$("vault-extra-list").children.length>=7;
}
function vaultRows(){return [...$("vault-extra-list").children].map(card=>({directory:card.querySelector('[data-field="directory"]').value,location_kind:card.querySelector('[data-field="location_kind"]').value,budget_gib:Number(card.querySelector('[data-field="budget_gib"]').value)}))}
function vaultLine(j){
  const parts=[j.phase];if(j.last_error)parts.push("Échec précédent ("+new Date(j.last_error_at*1000).toLocaleTimeString("fr-FR")+") : "+j.last_error);if(j.verified_at)parts.push("Vérifiée le "+new Date(j.verified_at*1000).toLocaleString("fr-FR"));if(j.history!=null)parts.push(j.history+" version(s) historique(s)");if(j.recovery_files!=null)parts.push(j.recovery_files+" fichier(s) de reprise");if(j.history_warning)parts.push(j.history_warning);if(j.used_gib!=null)parts.push(vaultBytes(j.used_gib*1024**3)+" occupés au total");if(j.freed_bytes>0)parts.push(vaultBytes(j.freed_bytes)+" libérés");
  if(j.total_bytes!=null){parts.push(vaultBytes(j.done_bytes)+" / "+vaultBytes(j.total_bytes));if(j.progress!=null)parts.push(Math.round(j.progress)+" %")}
  if(j.speed_bps>0&&j.state==="copie")parts.push(vaultBytes(j.speed_bps)+"/s");
  if(j.eta_seconds!=null&&j.eta_seconds>0&&j.state==="copie")parts.push(etaText(j.eta_seconds)+" restantes (estimation)");
  return parts.filter(Boolean).join(" · ")
}
function drawVault(r,fill=false){
  const c=r.config,a=r.result,rows=r.destinations||[];
  if(fill){
    $("vault-kind").value=c.location_kind||"local";$("vault-path").value=c.directory;$("vault-budget").value=c.budget_gib;$("vault-interval").value=c.interval_minutes;$("vault-sources").value=c.max_sources;$("vault-enabled").checked=c.enabled;$("vault-db").checked=c.backup_database;$("vault-history").value=c.history_count??3;$("vault-learning").checked=c.on_learning!==false;$("vault-intelligence").checked=!!c.backup_intelligence;
    $("vault-extra-list").replaceChildren();for(const extra of c.extra_destinations||[])vaultExtra(extra)
  }
  for(const id of ["vault-kind","vault-path","vault-pick","vault-budget","vault-interval","vault-sources","vault-enabled","vault-db","vault-history","vault-learning","vault-intelligence","vault-save"])$(id).disabled=r.running;
  $("vault-extra-list").querySelectorAll("input,select,button").forEach(e=>e.disabled=r.running);
  $("vault-add").disabled=r.running||$("vault-extra-list").children.length>=7;
  $("vault-sync").disabled=r.running||!c.enabled;$("vault-cancel").classList.toggle("hidden",!r.running);
  const finished=rows.filter(j=>j.state==="terminé").length;
  $("vault-status").textContent=r.running?"Synchronisation… "+finished+"/"+rows.length+" destinations terminées":a.error?a.error:a.ok?a.notes+" notes archivées · "+(a.succeeded??1)+" destination(s) vérifiée(s)":"Pas encore de synchronisation.";
  const openHistory=new Set([...$("vault-progress-list").querySelectorAll(".note-item")].filter(x=>x.querySelector("details")?.open).map(x=>x.dataset.directory));
  $("vault-progress-list").replaceChildren(...rows.map(j=>{
    const row=el("div","note-item"),body=el("div","download-status"),bar=document.createElement("progress");row.append(body);
    row.dataset.directory=j.directory;body.style.flex="1";bar.max=100;bar.setAttribute("aria-label","Synchronisation de "+j.directory);if(j.progress!=null)bar.value=j.progress;
    body.append(el("strong","",j.directory),el("p","hint",vaultLine(j)),bar);
    if(j.history_versions?.length){const history=el("details"),summary=el("summary","","Versions à reprendre");history.open=openHistory.has(j.directory);history.append(summary);for(const v of j.history_versions){const line=el("div","hint",new Date(v.date*1000).toLocaleString("fr-FR")+" · "+(v.portable?"Portable":v.database?"Base complète":"Fiches")+" · "+v.path);history.append(line)}body.append(history)}return row
  }));
  if(r.running&&!vaultPreviousRunning){vaultSeen=true;vaultDismissed=false}
  vaultPreviousRunning=r.running;
  $("vault-chat-banner").classList.toggle("hidden",!vaultSeen||vaultDismissed);
  if(vaultSeen&&!vaultDismissed){
    $("vault-chat-title").textContent=r.running?"Sauvegarde Atlas · "+finished+"/"+rows.length:"Sauvegarde Atlas · "+(a.ok?"Terminée":"À vérifier");
    const pending=rows.filter(j=>["copie","analyse","attente"].includes(j.state));
    $("vault-chat-text").textContent=pending.length?pending.map(j=>j.directory+" · "+vaultLine(j)).join(" | "):$("vault-status").textContent;
    const bar=$("vault-chat-bar"),measurable=rows.length&&rows.every(j=>j.total_bytes!=null),total=rows.reduce((n,j)=>n+(j.total_bytes||0),0),done=rows.reduce((n,j)=>n+(j.done_bytes||0),0);
    if(!r.running)bar.value=a.ok?100:0;else if(measurable&&total)bar.value=Math.min(99,100*done/total);else bar.removeAttribute("value");
    $("vault-chat-hide").classList.toggle("hidden",r.running)
  }
}
async function reloadVault(fill=false){
  if(vaultBusy&&!fill)return;vaultBusy=true;
  try{drawVault(await api("/api/vault"),fill)}
  catch(e){if($("storage-dialog").open)$("vault-status").textContent=e.message}
  finally{vaultBusy=false}
}
$("storage-open").onclick=()=>{$("storage-dialog").showModal();reloadVault(true);loadPlaces()};
$("vault-chat-open").onclick=()=>$("storage-open").click();
$("vault-chat-hide").onclick=()=>{vaultDismissed=true;$("vault-chat-banner").classList.add("hidden")};
$("vault-add").onclick=()=>vaultExtra();
$("vault-pick").onclick=()=>chooseVaultFolder($("vault-path"),$("vault-pick"));
$("vault-intelligence").onchange=()=>{if($("vault-intelligence").checked)$("vault-db").checked=true};
$("vault-db").onchange=()=>{if(!$("vault-db").checked)$("vault-intelligence").checked=false};
$("vault-save").onclick=async()=>{try{if($("vault-db").checked&&!confirm("La base complète et la sauvegarde portable contiennent des données privées (conversations, corrections, fichiers et voix selon les options). Confirmer sur toutes tes destinations de confiance ?"))return;drawVault(await api("/api/vault/config",{directory:$("vault-path").value,location_kind:$("vault-kind").value,budget_gib:Number($("vault-budget").value),interval_minutes:Number($("vault-interval").value),max_sources:Number($("vault-sources").value),enabled:$("vault-enabled").checked,backup_database:$("vault-db").checked,history_count:Number($("vault-history").value),on_learning:$("vault-learning").checked,backup_intelligence:$("vault-intelligence").checked,extra_destinations:vaultRows()}),true)}catch(e){dialogError(e)}};
$("vault-sync").onclick=async()=>{try{const r=await api("/api/vault/run",{});vaultSeen=true;vaultDismissed=false;drawVault(r)}catch(e){dialogError(e)}};
$("vault-cancel").onclick=()=>api("/api/vault/cancel",{}).then(drawVault,dialogError);
setInterval(()=>{if($("managed-dialog").open)reloadManaged()},5000);
setInterval(()=>reloadVault(),2000);

function updateBackendProfile(){
  const strata=$("backend-profile").value==="strata";
  $("backend-strata-hint").hidden=!strata;$("backend-effort").disabled=!strata;$("strata-maintenance").hidden=!strata;if(strata)refreshStrataUpdate(true);
}
let strataUpdateTimer=null;
async function refreshStrataUpdate(fill=false){
  try{const r=await api("/api/strata/update/status",{});
    if(fill&&!$("strata-folder").value)$("strata-folder").value=r.folder||"";
    $("strata-update").disabled=!!r.running;$("strata-update-status").textContent=r.message+(r.log?" Journal : "+r.log:"");
    if(strataUpdateTimer)clearTimeout(strataUpdateTimer);
    if(r.running)strataUpdateTimer=setTimeout(()=>refreshStrataUpdate(false),2000);
  }catch(e){$("strata-update-status").textContent=e.message}
}
$("strata-update").onclick=async()=>{
  const folder=$("strata-folder").value.trim();
  if(!folder||!confirm("Exécuter le script officiel de mise à jour dans ce dossier Strata de confiance ? Strata doit être arrêté. Le script peut télécharger des fichiers et demander une intervention. Aucun démarrage automatique du modèle."))return;
  $("strata-update").disabled=true;
  try{await api("/api/strata/update",{folder,confirm:true});await refreshStrataUpdate(false)}
  catch(e){$("strata-update").disabled=false;dialogError(e)}
};
$("backend-profile").onchange=()=>{
  if($("backend-profile").value==="strata"&&Number($("backend-port").value)===0){$("backend-port").value=8080;$("backend-ctx").value=8192;$("backend-predict").value=2048}
  updateBackendProfile();
};
$("backend-save").onclick=async()=>{try{if(Number($("backend-port").value)>0&&!confirm("Ce serveur local est-il sous ton contrôle et sans relais cloud ?"))return;await api("/api/backend/config",{port:Number($("backend-port").value),profile:$("backend-profile").value,ctx:Number($("backend-ctx").value),predict:Number($("backend-predict").value),effort:$("backend-effort").value,vision:$("backend-vision").value});$("backend-result").textContent="Réglages enregistrés. Teste la liaison.";await reloadManaged(true);refreshStatus()}catch(e){dialogError(e)}};
$("backend-test").onclick=async()=>{const b=$("backend-test");b.disabled=true;$("backend-result").textContent="Vérification de la liaison locale…";try{const r=await api("/api/backend/test",{});$("backend-result").textContent=r.message+(r.models.length?" "+r.models.join(", "):"");refreshStatus()}catch(e){$("backend-result").textContent="Test impossible.";dialogError(e)}finally{b.disabled=false}};

// --- Téléchargement d'une IA (v0.27.0) : quantité, débit, temps restant, annuler, reprendre ---
const goText=n=>n.toLocaleString("fr-FR",{maximumFractionDigits:1})+" Go";
const etaText=s=>s<60?"moins d'une minute":s<3600?"environ "+Math.round(s/60)+" min":"environ "+Math.floor(s/3600)+" h "+String(Math.floor(s%3600/60)).padStart(2,"0");
function downloadLine(d){
  if(d.stage==="essai")return "terminé, Atlas pose une question à cette IA";
  const parts=[d.progress+" %"];
  if(d.total)parts.push((d.done/1e9).toLocaleString("fr-FR",{maximumFractionDigits:1})+" sur "+goText(d.total/1e9));
  if(d.speed)parts.push((d.speed/1e6).toLocaleString("fr-FR",{maximumFractionDigits:1})+" Mo/s");
  if(d.eta)parts.push("reste "+etaText(d.eta));
  return parts.join(" · ");
}
const downloadText=d=>d.active&&d.stage==="telechargement"?d.text+" · "+downloadLine(d):d.text;
async function cancelDownload(){
  const d=state.status?.download||{};
  if(!confirm("Annuler le téléchargement"+(d.name?" de "+d.name:"")+" ? La partie déjà reçue ne sera pas gardée. Pour une simple pause, ferme Atlas : il reprendra au prochain démarrage."))return;
  try{await api("/api/engine/cancel",{});wantedModel.name="";await refreshAfterDownload()}catch(e){dialogError(e)}
}
async function resumeDownload(){try{await api("/api/engine/resume",{});await refreshAfterDownload()}catch(e){dialogError(e)}}
const refreshAfterDownload=()=>Promise.all([reloadInstalled(),reloadCatalog(),refreshStatus()]);
// Les boutons ne sont refaits que si leur état change : un clic n'est jamais perdu pendant l'actualisation.
function downloadActions(id,d){
  const box=$(id),want=d.active&&d.can_cancel?"annuler":!d.active&&d.can_resume?"reprendre":"";
  box.classList.toggle("hidden",!want);if(box.dataset.want===want)return;box.dataset.want=want;
  const b=want==="annuler"?button("Annuler",cancelDownload,"secondary"):want?button("Reprendre",resumeDownload,"primary"):null;
  if(b)b.title=want==="annuler"?"Arrêter ce téléchargement et effacer la partie reçue":"Continuer là où le téléchargement s'est arrêté";
  box.replaceChildren(...(b?[b]:[]));
}

// --- Catalogue ouvert, mises à jour des IA et fichiers d'origine (v0.28.0) ---
const hub={data:null,open:"",stamp:"",versions:{}};
const COLORS={ok:"Convient",attention:"Lente",erreur:"Impossible"};
function fitLine(r){const p=el("small","");p.append(el("span","fit-dot "+r.state),document.createTextNode(COLORS[r.state]+" · "+(r.installed||r.disk_ok!==false?r.why:"Pas assez de place sur le disque.")));return p}
async function hubInstall(name,gb,free,label=name){
  if(!confirm("Télécharger "+label+" ? "+goText(gb)+". Atlas vérifie ensuite qu'elle répond"+(free?". Elle est sans refus : elle ne servira qu'aux niveaux « Non censuré » et « Extrême ».":", puis l'utilise dans le chat.")))return;
  try{
    const r=await api("/api/hub/install",{name,confirm:true,free});
    if(r.installed)showNotice(label+" est déjà installée.");
    else if(free)showNotice("Quand elle sera prête, appuie sur « Utiliser » dans « Mes IA installées ».");
    else{wantedModel.name=name;wantedModel.since=Date.now()}
    await Promise.all([reloadHub(),refreshAfterDownload()]);$("catalogue-progress").scrollIntoView({block:"center"});
  }catch(e){dialogError(e)}
}
async function useFree(name){
  await api("/api/hub/free",{name});await refreshStatus();
  if(!uncensored.on){$("freedom").value="libre";$("freedom").dispatchEvent(new Event("change"))}
}
const placeText=m=>m.mem&&m.mem<m.gb?goText(m.gb)+" sur le disque, "+goText(m.mem)+" en mémoire":goText(m.gb);
const secondTag=()=>{const t=el("span","pill","Second moteur");t.title="Cette IA tourne avec llama.cpp, qu'Atlas installe tout seul";return t};
function hubRow(m,busy){
  const row=el("div","note-item installed-row"),text=el("div"),tags=el("div","installed-tags");
  text.append(el("strong","",m.label),el("small","",m.about+" "+placeText(m)+"."),fitLine(m));
  if(m.vision)tags.append(el("span","pill","Voit les images"));if(m.uncensored)tags.append(el("span","pill off","Sans refus"));if(m.llama&&!m.blocked)tags.append(secondTag());
  if(m.installed)tags.append(el("span","pill tested","Installée"));if(tags.childElementCount)text.append(tags);learningTag(text,m.learning);
  const b=iconButton("save","Installer",()=>hubInstall(m.id,m.gb,m.uncensored,m.label),"install-button");b.title="Installer "+m.label;b.setAttribute("aria-label",b.title);
  b.disabled=busy||m.blocked||m.state==="erreur"||!m.disk_ok;row.append(text);if(!m.installed)row.append(b);return row;
}
async function reloadHub(){
  if(!$("catalogue-dialog").open)return;
  try{
    const d=await api("/api/hub"),busy=d.download.active;hub.data=d;
    const stamp=JSON.stringify([d.mode,d.modes,d.models,d.sources,busy]);if(stamp===hub.stamp)return;hub.stamp=stamp;
    const mode=$("hub-mode");mode.replaceChildren(...d.modes.map(m=>new Option(m.label,m.id)));mode.value=d.mode;
    const now=d.modes.find(m=>m.id===d.mode);$("hub-mode-about").textContent=now.about;
    $("hub-best-row").replaceChildren(now.best?hubRow(now.best,busy):el("p","hint","Aucune IA de la sélection ne tient sur ce PC dans ce mode. Essaie un autre mode, ou regarde les modèles classiques plus bas."));
    $("hub-selection").replaceChildren(...d.models.map(m=>hubRow(m,busy)));
    const source=$("hub-source"),old=source.value;
    source.replaceChildren(new Option("Toutes mes sources",""),...d.sources.filter(s=>s.on).map(s=>new Option(s.label,s.id)),new Option("Tout Hugging Face","*"));
    source.value=[...source.options].some(o=>o.value===old)?old:"";
    $("hub-sources").replaceChildren(...d.sources.map(s=>{
      const row=el("div","hub-source"),l=el("label","memory-toggle"),c=el("input");c.type="checkbox";c.checked=s.on;c.title="Montrer ou cacher "+s.label;
      c.addEventListener("change",()=>hubSource({action:"show",id:s.id,on:c.checked}));l.append(c,document.createTextNode(" "+s.label+(s.uncensored&&!/refus/.test(s.label)?" (sans refus)":"")));row.append(l);
      if(s.mine)row.append(button("Retirer",()=>hubSource({action:"remove",id:s.id}),"link-inline"));return row}));
    for(const b of document.querySelectorAll("#hub-results .install-button"))b.disabled=busy||b.dataset.no==="1";
  }catch(e){$("hub-mode-about").textContent=e.message}
}
async function hubSource(body){try{await api("/api/hub/source",body);await reloadHub();return true}catch(e){dialogError(e);hub.stamp="";await reloadHub();return false}}
$("hub-mode").addEventListener("change",async()=>{try{await api("/api/hub/mode",{mode:$("hub-mode").value});await reloadHub();refreshStatus()}catch(e){dialogError(e)}});
$("hub-add-go").addEventListener("click",async()=>{
  const b=$("hub-add-go");b.disabled=true;b.textContent="Vérification…";
  if(await hubSource({action:"add",value:$("hub-add").value,free:$("hub-add-free").checked})){$("hub-add").value="";$("hub-add-free").checked=false}
  b.disabled=false;b.textContent="Ajouter";
});
$("hub-search").addEventListener("submit",async e=>{
  e.preventDefault();$("hub-message").textContent="Recherche…";$("hub-results").replaceChildren();
  try{
    const r=await api("/api/hub/search?"+new URLSearchParams({q:$("hub-query").value,source:$("hub-source").value,sort:$("hub-sort").value}));
    $("hub-message").textContent=(r.rows.length?r.rows.length+" résultat"+(r.rows.length>1?"s":"")+". « Versions » montre les tailles et ce qui convient à ton PC.":"Aucun résultat.")+(r.errors.length?" Une source n'a pas répondu : "+r.errors[0]:"");
    $("hub-results").replaceChildren(...r.rows.map(hubResult));
  }catch(x){$("hub-message").textContent=x.message}
});
function hubResult(r){
  const row=el("div","note-item installed-row"),text=el("div"),tags=el("div","installed-tags");
  text.append(el("strong","",r.id),el("small","",r.kind==="ollama"?"Ollama":[r.params_b?r.params_b.toLocaleString("fr-FR")+" milliards de paramètres":"",r.downloads.toLocaleString("fr-FR")+" téléchargements","modifiée le "+new Date(r.date).toLocaleDateString("fr-FR")].filter(Boolean).join(" · ")));
  if(r.uncensored){tags.append(el("span","pill off","Sans refus"));text.append(tags)}
  learningTag(text,{state:"unknown",label:"Compatibilité à vérifier",detail:"Vérification du fichier après installation."});row.append(text);
  if(r.kind==="ollama"){const b=iconButton("save","Installer",()=>hubInstallOllama(r),"install-button");row.append(b);return row}
  const b=button("Versions",async()=>{
    const old=row.querySelector(".hub-versions");if(old){old.remove();return}
    b.disabled=true;b.textContent="Lecture…";
    try{row.append(hubVersions(await api("/api/hub/repo?id="+encodeURIComponent(r.id))))}catch(x){dialogError(x)}
    b.disabled=false;b.textContent="Versions";
  });b.title="Voir les tailles de "+r.id;row.append(b);return row;
}
async function hubInstallOllama(r){
  if(!confirm("Installer "+r.id+" depuis Ollama ? Atlas lit d'abord sa taille et refuse si elle ne tient pas sur ce PC."))return;
  try{await api("/api/hub/install",{name:r.id,confirm:true,free:r.uncensored});if(!r.uncensored){wantedModel.name=r.id;wantedModel.since=Date.now()}await Promise.all([reloadHub(),refreshAfterDownload()])}catch(e){dialogError(e)}
}
function hubVersions(d){
  const box=el("div","hub-versions"),head=el("small","","Licence : "+d.license+(d.vision?" · voit les images":"")+(d.gated?" · demande un compte Hugging Face":"")+" · "),link=el("a","","page de l'éditeur");
  link.href=d.url;link.target="_blank";link.rel="noopener";head.append(link);box.append(head);
  // Les versions trop compressées ou impossibles restent consultables, mais repliées.
  const good=d.variants.filter(v=>v.state!=="erreur"&&!v.weak),rest=d.variants.filter(v=>!good.includes(v));
  const line=v=>{
    const row=el("div","hub-version"),t=el("div");t.append(el("strong","",(v.quant||v.file)+" · "+placeText(v)+(v.best?" · conseillée":"")),fitLine(v));
    if(v.weak&&!v.blocked)t.append(el("small","","Très compressée : réponses souvent mauvaises."));learningTag(t,v.learning);row.append(t);
    if(v.llama&&!v.blocked)row.append(secondTag());
    if(v.installed)row.append(el("span","pill tested","Installée"));
    else{const b=iconButton("save","Installer",()=>hubInstall(v.name,v.gb,d.uncensored),"install-button"),no=v.state==="erreur"||!v.disk_ok||d.gated;b.dataset.no=no?"1":"";b.disabled=no||hub.data?.download.active;b.title="Installer "+v.file;b.setAttribute("aria-label",b.title);row.append(b)}
    return row};
  box.append(...good.sort((a,b)=>b.best-a.best||b.gb-a.gb).map(line));
  if(!d.variants.length)box.append(el("p","hint","Aucun fichier installable dans ce dépôt."));
  if(rest.length){const more=el("details"),s=el("summary","",rest.length+" autre"+(rest.length>1?"s":"")+" version"+(rest.length>1?"s":"")+" déconseillée"+(rest.length>1?"s":""));more.append(s,...rest.map(line));box.append(more)}
  return box;
}
function drawUpdates(u){
  const count=u.rows.length+u.proposals.length,badge=$("hub-count");badge.textContent=count;badge.classList.toggle("hidden",!count);
  if(!$("installed-dialog").open)return;
  $("hub-daily").checked=u.daily;$("hub-check").disabled=u.checking;$("hub-check").textContent=u.checking?"Recherche…":"Chercher maintenant";
  $("hub-updates-text").textContent=u.error||(u.at?"Dernier contrôle : "+new Date(u.at*1000).toLocaleString("fr-FR",{dateStyle:"short",timeStyle:"short"})+". ":"Pas encore de contrôle. ")+(count?"Atlas propose, tu décides.":u.at?"Rien de nouveau.":"")+(u.failed.length?" Non vérifiées : "+u.failed.map(f=>f.name).join(", ")+".":"");
  const busy=!!state.status?.download.active,stamp=JSON.stringify([u.rows,u.proposals,busy]),list=$("hub-updates-list");if(list.dataset.stamp===stamp)return;list.dataset.stamp=stamp;
  const make=(title,detail,label,go,key)=>{const row=el("div","note-item installed-row"),t=el("div"),b=button(label,go);t.append(el("strong","",title),el("small","",detail));b.disabled=busy;
    row.append(t,b,button("Ignorer",async()=>{try{drawUpdates(await api("/api/hub/ignore",{key}))}catch(e){dialogError(e)}}));return row};
  list.replaceChildren(...u.rows.map(r=>make(r.name,r.kind==="version"?"Nouvelle version publiée · "+goText(r.gb)+" à télécharger. L'ancienne est gardée jusqu'à la fin de l'essai.":"Réglages corrigés par l'éditeur. Les poids ne changent pas.","Mettre à jour",()=>hubUpdate(r),r.key)),
    ...u.proposals.map(p=>make(p.label,"Plus récente que "+p.old.join(", ")+". "+p.about+" "+goText(p.gb)+". Ton IA actuelle reste installée.","Installer",()=>hubInstall(p.id,p.gb,p.uncensored,p.label),p.key)));
}
async function hubUpdate(r){
  if(!confirm("Mettre à jour "+r.name+" ? "+(r.kind==="version"?goText(r.gb)+" à télécharger. ":"")+"Si la nouvelle version ne répond pas, Atlas remet l'ancienne."))return;
  try{await api("/api/hub/update",{name:r.name,confirm:true});await refreshAfterDownload()}catch(e){dialogError(e)}
}
async function reloadUpdates(){try{drawUpdates(await api("/api/hub/updates"))}catch(e){}}
$("hub-check").addEventListener("click",async()=>{try{await api("/api/hub/check",{});await reloadUpdates()}catch(e){dialogError(e)}});
$("hub-daily").addEventListener("change",()=>api("/api/hub/daily",{on:$("hub-daily").checked}).catch(dialogError));
async function reloadOriginals(fill){
  if(!$("installed-dialog").open)return;
  try{const o=await api("/api/originals");if(fill){$("originals-folder").value=o.folder;$("originals-auto").checked=o.auto}
    $("originals-text").textContent=o.job.active?o.job.text+(o.job.progress?" "+o.job.progress+" %":""):o.job.text;hub.storing=o.job.active}catch(e){}
}
$("originals-save").addEventListener("click",async()=>{try{await api("/api/originals/config",{folder:$("originals-folder").value,auto:$("originals-auto").checked});await reloadOriginals(true);$("originals-text").textContent="Enregistré."}catch(e){dialogError(e)}});
async function keepOriginal(name){try{await api("/api/originals/keep",{name});await reloadOriginals();$("originals-text").scrollIntoView({block:"center"});setTimeout(reloadInstalled,1500)}catch(e){dialogError(e)}}
setInterval(()=>{if($("installed-dialog").open){reloadUpdates();reloadOriginals()}},3000);
reloadUpdates();setInterval(reloadUpdates,300000);

// --- Mes IA installées (v0.22.0) ---
const wantedModel={name:"",since:0};   // IA choisie avec la disquette : le chat la prend dès qu'elle est prête
let testingModel="";                   // IA à laquelle Atlas pose une question en ce moment
function useModel(name){
  wantedModel.name="";
  if(uncensored.on)levelSet("normal");   // sinon le menu « Modèle » reste ignoré
  $("model").value=name;updatePrivacy();
}
function useWhenReady(s){
  const name=wantedModel.name;if(!name||state.busy||s.download.active)return;
  if(/^Échec/.test(s.download.text)){wantedModel.name="";showNotice(s.download.text)}   // téléchargée ou non, elle ne répond pas
  else if(s.models.includes(name)){useModel(name);showNotice(name+" est installée. Atlas l'utilise maintenant dans le chat.")}
  else if(Date.now()-wantedModel.since>4000){wantedModel.name="";showNotice(name+" n'a pas pu être installée. "+s.download.text)}
}
$("model").addEventListener("change",()=>{wantedModel.name=""});   // un choix fait à la main pendant le téléchargement passe avant
function installButton(row,disabled){
  const b=iconButton("save","Installer",()=>installCatalog(row),"install-button");b.disabled=disabled;
  b.title="Installer "+row.name+" et l'utiliser";b.setAttribute("aria-label",b.title);return b;
}
function learningTag(parent,info){
  if(!info)return;
  const tag=el("span","pill "+(info.state==="compatible"?"tested":info.state==="conditional"?"warn":"off"),info.label);
  tag.title=info.detail;parent.append(tag,el("small","",info.detail));
}
function trashButton(name,disabled){
  const b=iconButton("trash","",()=>askDelete(name),"trash-button");b.disabled=!!disabled;
  b.title="Supprimer "+name;b.setAttribute("aria-label",b.title);return b;
}
async function reloadInstalled(){
  if(!$("installed-dialog").open)return;
  try{
    const d=await api("/api/models/installed"),busy=d.download.active,chosen=uncensored.on?state.status?.uncensored?.model?.name:$("model").value;
    $("installed-summary").textContent=d.ready?d.models.length+" IA · "+goText(d.total_gb)+" utilisés · "+goText(d.disk_free)+" libres sur le disque":d.message;
    $("installed-progress").classList.toggle("hidden",!busy&&!/^Échec/.test(d.download.text));$("installed-bar").value=d.download.progress;downloadActions("installed-actions",d.download);
    $("installed-text").textContent=downloadText(d.download)+(busy&&wantedModel.name?" · "+wantedModel.name+" servira dans le chat dès la fin.":"");
    drawSecond(d.second);
    const stamp=JSON.stringify([d.ready,d.models,d.available,busy,chosen,testingModel,d.default,modelWork]);if($("installed-list").dataset.stamp===stamp)return;$("installed-list").dataset.stamp=stamp;
    const list=$("installed-list"),more=$("installed-more");list.replaceChildren();more.replaceChildren();
    if(!d.ready)list.append(el("p","hint",d.models.length?"Ollama est arrêté : ses IA ne sont pas affichées.":"Le moteur est arrêté : Atlas ne peut pas lire tes IA."),button("Démarrer le moteur",async()=>{try{await api("/api/engine/start",{});setTimeout(reloadInstalled,1500)}catch(e){dialogError(e)}},"primary"));
    else if(!d.models.length)list.append(el("p","hint","Aucune IA installée. Choisis-en une ci-dessous."));
    for(const m of d.models){
      const row=el("div","note-item installed-row"),text=el("div"),tags=el("div","installed-tags");
      text.append(el("strong","",m.name),el("small","",m.label+" · "+goText(m.gb)));
      learningTag(text,m.learning);
      if(m.name===chosen)tags.append(el("span","pill","Choisie dans le chat"));
      if(m.name===d.default)tags.append(el("span","pill","Par défaut"));
      if(m.second)tags.append(secondTag());
      if(m.loaded)tags.append(el("span","pill loaded","En mémoire · "+m.loaded.split(" (")[0]));
      if(m.test)tags.append(el("span","pill "+(m.test.ok?"tested":"warn"),m.test.ok?"Essai réussi"+(m.test.speed?" · "+m.test.speed.toLocaleString("fr-FR")+" tokens/s":""):"Ne répond pas"));
      if(m.test&&!m.test.ok&&m.test.detail)text.append(el("small","",m.test.detail));
      if(m.original.length)text.append(el("small","","Fichier d'origine : "+m.original[0].path));
      if(m.shares.length)text.append(el("small","","Même fichier que "+m.shares.join(", ")+" : la place n'est comptée qu'une fois."));
      if(tags.childElementCount)text.append(tags);
      row.append(text);
      if(m.uncensored)row.append(button("Utiliser",()=>{$("installed-dialog").close();useFree(m.name).catch(dialogError)}));
      else if(m.chat)row.append(button("Utiliser",()=>{useModel(m.name);$("installed-dialog").close()}));
      const t=button(testingModel===m.name?"Essai en cours…":"Tester",()=>testModel(m.name));t.disabled=busy||!!testingModel||!!modelWork;t.title="Poser une question à "+m.name+" pour vérifier qu'elle répond";
      row.append(t);
      const go=button(modelWork===m.name?"Un instant…":m.loaded?"Décharger":"Démarrer",()=>loadModel(m.name,!!m.loaded));go.disabled=busy||!!testingModel||!!modelWork;
      go.title=m.loaded?"Retirer "+m.name+" de la mémoire. Le fichier reste sur le disque":"Charger "+m.name+" en mémoire : sa première réponse sera plus rapide";row.append(go);
      if(m.chat&&!m.uncensored){const b=button(m.name===d.default?"Ne plus choisir par défaut":"Par défaut",()=>defaultModel(m.name===d.default?"":m.name));b.title=m.name===d.default?"Laisser Atlas choisir selon ton matériel":"Utiliser "+m.name+" à chaque ouverture d'Atlas";row.append(b)}
      if(!m.original.length){const k=button("Garder l'original",()=>keepOriginal(m.name));k.disabled=busy||!!hub.storing;k.title="Ranger le fichier de "+m.name+" sous son vrai nom, dans ton dossier";row.append(k)}
      row.append(trashButton(m.name,busy||testingModel===m.name));list.append(row);
    }
    if(d.ready&&!d.available.length)more.append(el("p","hint","Aucune autre IA du catalogue ne tient dans la mémoire et le disque de ce PC en ce moment."));
    for(const r of d.available){
      const row=el("div","note-item installed-row"),text=el("div");text.append(el("strong","",r.name),el("small","",r.label+" · "+goText(r.gb)));
      learningTag(text,r.learning);row.append(text,installButton(r,busy));more.append(row);
    }
  }catch(e){$("installed-summary").textContent=e.message}
}
function drawSecond(s){
  const box=$("second-missing");if(!s||box.dataset.stamp===JSON.stringify(s.missing))return;box.dataset.stamp=JSON.stringify(s.missing);
  box.replaceChildren(...s.missing.map(n=>{const row=el("div","note-item installed-row"),t=el("div");t.append(el("strong","",n),el("small","","Fichiers introuvables. Rebranche le disque ou le NAS où ils sont."));
    row.append(t,button("Oublier",async()=>{if(!confirm("Retirer "+n+" de la liste ? Aucun fichier n'est effacé."))return;try{await api("/api/llama/forget",{name:n});reloadInstalled()}catch(e){dialogError(e)}}));return row}));
}
$("second-add").addEventListener("submit",async e=>{
  e.preventDefault();const b=$("second-go"),out=$("second-text");b.disabled=true;out.textContent="Lecture du fichier…";
  try{const r=await api("/api/llama/add",{path:$("second-path").value});$("second-path").value="";out.textContent=r.name+" est ajoutée. Atlas l'essaie…";await reloadInstalled();await testModel(r.name);out.textContent=$("installed-note").textContent}
  catch(x){out.textContent=x.message}
  b.disabled=false;
});
let modelWork="";
function installedNote(text){$("installed-note").textContent=text;$("installed-note").classList.remove("hidden")}
async function loadModel(name,loaded){
  modelWork=name;reloadInstalled();
  try{await api("/api/models/"+(loaded?"unload":"load"),{name});installedNote(loaded?name+" n'est plus en mémoire.":name+" est en mémoire, prête à répondre.")}catch(e){installedNote(e.message)}
  modelWork="";reloadInstalled();
}
async function defaultModel(name){
  try{await api("/api/models/default",{name});installedNote(name?name+" servira à chaque ouverture d'Atlas.":"Atlas choisit de nouveau l'IA selon ton matériel.");await refreshStatus();$("model").value="auto";updatePrivacy();reloadInstalled()}catch(e){installedNote(e.message)}
}
// Comparer deux IA : même question, l'une puis l'autre.
function compareChoices(){
  const names=state.status?.models||[];
  ["compare-a","compare-b"].forEach((id,i)=>{const s=$(id),old=s.value;s.replaceChildren(...names.map(n=>new Option(n,n)));s.value=names.includes(old)?old:names[Math.min(i,names.length-1)]||""});
  $("compare-go").disabled=names.length<2;if(names.length<2)$("compare-result").textContent="Il faut au moins deux IA installées pour comparer.";
}
$("compare-form").addEventListener("submit",async e=>{
  e.preventDefault();const box=$("compare-result"),names=[$("compare-a").value,$("compare-b").value],question=$("compare-question").value;
  if(names[0]===names[1]){box.textContent="Choisis deux IA différentes.";return}
  $("compare-go").disabled=true;box.replaceChildren();
  for(const name of names){
    const card=el("div","compare-card"),text=el("p","","Elle répond…");card.append(el("strong","",name),text);box.append(card);
    try{const r=await api("/api/models/ask",{name,question});text.textContent=r.answer||"Aucune réponse.";card.append(el("small","hint",(r.speed?r.speed.toLocaleString("fr-FR")+" tokens/s · ":"")+r.seconds.toLocaleString("fr-FR")+" s"))}
    catch(x){text.textContent=x.message}
  }
  $("compare-go").disabled=false;
});
async function testModel(name){
  testingModel=name;reloadInstalled();const note=$("installed-note");
  try{
    const r=await api("/api/models/test",{name});
    note.textContent=r.ok?name+" a répondu"+(r.speed?" à "+r.speed.toLocaleString("fr-FR")+" tokens par seconde":"")+".":name+" ne répond pas. "+r.detail;
  }catch(e){note.textContent=e.message}
  note.classList.remove("hidden");testingModel="";reloadInstalled();
}
async function askDelete(name){
  let d;try{d=await api("/api/models/installed")}catch(e){return dialogError(e)}
  const m=d.models.find(x=>x.name===name);if(!m)return alert(d.ready?name+" n'est plus installée.":d.message);
  const box=$("delete-model-text"),say=t=>box.append(el("p","hint",t));box.replaceChildren();
  $("delete-model-title").textContent="Veux-tu vraiment supprimer "+name+" ?";
  const size=el("p","delete-size");box.append(size);let both=null;
  if(m.shares.length){
    const l=el("label","memory-toggle");both=el("input");both.type="checkbox";both.checked=true;
    l.append(both,document.createTextNode(" Supprimer aussi "+m.shares.join(", ")+", qui utilise le même fichier"));box.append(l);
  }
  let original=null;
  if(m.original.length&&!m.second){const l=el("label","memory-toggle");original=el("input");original.type="checkbox";l.append(original,document.createTextNode(" Supprimer aussi le fichier d'origine rangé dans ton dossier"));box.append(l)}
  const last=el("p","notice");box.append(last);
  const kept=m.second&&!m.mine;
  const show=()=>{
    const gone=[name,...(both?.checked?m.shares:[])];
    size.textContent=kept?"Elle quitte la liste d'Atlas. Son fichier t'appartient : il reste où il est.":both&&!both.checked?"Aucune place ne sera libérée : l'autre IA garde le fichier.":original&&!original.checked&&m.original.some(f=>f.linked)?"Aucune place ne sera libérée : le fichier d'origine reste dans ton dossier.":goText(m.gb)+" seront libérés sur le disque.";
    const alone=!d.models.some(x=>x.chat&&!x.uncensored&&!gone.includes(x.name));
    last.classList.toggle("hidden",!alone||m.uncensored||!m.chat);last.textContent="C'est ta dernière IA normale : sans elle, Atlas ne pourra plus répondre avec ce PC, jusqu'à ce que tu en installes une autre.";
  };
  for(const c of [both,original])if(c)c.addEventListener("change",show);show();
  if(m.loaded)say("Elle est en mémoire : Atlas la décharge d'abord.");
  if(m.uses.length)say("Utilisée par : "+m.uses.join(", ")+". Atlas reprendra son choix habituel.");
  say("Tes conversations, tes souvenirs et tes réglages restent. "+(kept?"Tu pourras l'ajouter de nouveau.":"Pour retrouver cette IA, il faudra la télécharger de nouveau."));
  $("delete-model-ok").disabled=false;$("delete-model-cancel").disabled=false;
  $("delete-model-ok").onclick=async()=>{
    $("delete-model-ok").disabled=$("delete-model-cancel").disabled=true;
    try{
      const r=await api("/api/models/delete",{name,also:both?.checked?m.shares:[],original:!!original?.checked,confirm:true}),note=$("installed-note");
      note.textContent=r.deleted.join(", ")+" : supprimé."+(r.freed_gb?" "+goText(r.freed_gb)+" libérés.":"");note.classList.remove("hidden");
    }catch(e){dialogError(e)}
    $("delete-model-dialog").close();await Promise.all([reloadInstalled(),reloadCatalog(),refreshStatus()]);
  };
  $("delete-model-dialog").showModal();
}
$("delete-model-cancel").onclick=()=>$("delete-model-dialog").close();
$("installed-open").onclick=()=>{$("installed-note").classList.add("hidden");$("installed-list").dataset.stamp="";$("installed-dialog").showModal();compareChoices();reloadInstalled();reloadUpdates();reloadOriginals(true)};
$("installed-catalogue").onclick=()=>{$("installed-dialog").close();$("catalogue-open").click()};
setInterval(reloadInstalled,3000);

async function installCatalog(row){
  if(!row)return alert("Aucun modèle correspondant ne rentre dans le budget estimé.");
  if(row.installed){alert(row.name+" est déjà disponible.");return}
  if(!confirm("Télécharger "+row.name+" ? "+row.gb+" Go "+(row.backend==="pipeline"?"de budget disque conseillé (poids complets)":"environ. "+(row.vision?"Atlas l'utilisera quand tu joindras une image":"Atlas l'utilisera dans le chat dès la fin"))+" ; aucun service IA cloud."))return;
  try{const r=await api("/api/catalogue/install",{backend:row.backend,id:row.id,confirm:true});if(row.backend==="pipeline")alert(r.installed?"Modèle déjà présent.":"Téléchargement lancé en arrière-plan.");else if(!row.vision){wantedModel.name=row.id;wantedModel.since=Date.now()}await Promise.all([reloadCatalog(),reloadInstalled()]);if(row.backend!=="pipeline")for(const id of ["installed-progress","catalogue-progress"])$(id).scrollIntoView({block:"center"});refreshStatus()}catch(e){dialogError(e)}
}
async function reloadCatalog(){
  if(! $("catalogue-dialog").open)return;
  try{
    const c=await api("/api/catalogue"),busy=c.download.active||c.pipeline_download.active;
    $("catalogue-hardware").textContent=c.hardware.ram_free+" Go RAM libre · "+([...(c.hardware.gpu||[]),...(c.hardware.gpu_other||[])].map(g=>g.name+" "+(g.free==null?g.vram+" Go VRAM totale":g.free+" Go libres")).join(" / ")||"CPU") +" · disque Ollama libre "+c.ollama_disk_free+" Gio";
    $("catalogue-progress").textContent=downloadText(c.download)||(c.ollama_ready?"Aucun téléchargement en cours.":"Le moteur est arrêté : Atlas le démarrera tout seul quand tu installeras une IA.");downloadActions("catalogue-actions",c.download);
    $("catalogue-bar").value=c.download.progress;
    for(const purpose of ["general","code"]){
      const b=$("catalogue-"+purpose),r=c.recommended[purpose];b.textContent=r?(r.installed?"Déjà installé : ":"Installer "+(purpose==="code"?"codeur":"généraliste")+" : ")+r.name:"Aucun "+(purpose==="code"?"codeur":"généraliste")+" adapté";
      b.disabled=!r||r.installed||busy;b.onclick=()=>installCatalog(r);
    }
    $("catalogue-local").replaceChildren();
    for(const r of c.models){
      const item=el("div","note-item"),desc=el("div");item.dataset.model=r.name;
      desc.append(el("strong","",r.name+" • "+r.label),el("small","",r.gb+" Go · "+(r.installed?"Installé":!r.disk_ok?"Disque insuffisant":r.fit?(r.multi_gpu?"Estimation multi-GPU":"Estimation compatible"):"Mémoire insuffisante")));
      learningTag(desc,r.learning);item.append(desc);
      if(r.installed)item.append(button("Utiliser",()=>{useModel(r.name);$("catalogue-dialog").close()}),trashButton(r.name,busy));
      else item.append(installButton(r,busy||!r.fit||!r.disk_ok));
      $("catalogue-local").append(item);
    }
    $("catalogue-distributed-info").textContent="Dossier : "+c.pipeline_root+" · "+c.pipeline_disk_free+" Gio libres. "+(c.pipeline_ready?"Environnement distribué détecté.":"Lance d'abord INSTALLER_DISTRIBUE.bat.")+" Ne pas confondre espace disque et mémoire de calcul.";
    $("catalogue-distributed").replaceChildren();
    for(const r of c.distributed){
      const item=el("div","note-item"),desc=el("div");desc.append(el("strong","",r.name+" • "+r.label),el("small","",r.gb+" Gio conseillés · "+(r.installed?"Préparé":r.disk_ok?"Espace disque estimé disponible":"Disque insuffisant")));
      const b=button(r.installed?"Préparé":"Préparer",()=>installCatalog(r));b.disabled=r.installed||busy||!r.disk_ok||!c.pipeline_ready;item.append(desc,b);$("catalogue-distributed").append(item);
    }
    $("catalogue-pipeline-log").textContent=[c.pipeline_download.message,c.pipeline_download.log].filter(Boolean).join(" — ");
    $("catalogue-stop").disabled=!c.pipeline_download.active;
  }catch(e){$("catalogue-hardware").textContent=e.message}
}
$("catalogue-open").onclick=()=>{$("catalogue-dialog").showModal();hub.stamp="";reloadCatalog();reloadHub()};
$("catalogue-stop").onclick=async()=>{if(confirm("Arrêter ce téléchargement ? La reprise dépend du cache.")){try{await api("/api/catalogue/stop",{});await reloadCatalog()}catch(e){dialogError(e)}}};
async function reloadRig(fill=false){
  if(!$("rig-dialog").open)return;
  try{const r=await api("/api/rig"),c=r.config,s=r.status;
    if(fill){for(const k of ["name","bind","base","port","role"])$("rig-"+k).value=c[k];$("rig-gpus").value=c.gpus==="auto"?"auto":c.gpus.join(",");$("rig-cpu").checked=c.cpu;
      $("rig-ram").value=c.ram_gib;$("rig-vram").value=c.vram_gib;$("rig-threads").value=c.cpu_threads;$("rig-root").value=c.model_root}
    $("rig-state").textContent=(s.running?"Rig actif":"Rig arrêté")+" · "+(s.message||"");
    const list=$("rig-telemetry");list.replaceChildren();
    for(const g of (s.telemetry||[])){list.append(el("p","hint",g.name+" · "+(g.temperature_c??"—")+" °C · "+(g.power_w??"—")+" W · "+(g.utilization_pct??"—")+" % · VRAM "+(g.vram_used_mib??"—")+"/"+(g.vram_total_mib??"—")+" Mio"))}
    for(const w of (s.workers||[])){list.append(el("p","hint",(w.name||w.device||"Nœud")+" · "+(w.online?"actif":"hors ligne")))}
  }catch(e){$("rig-state").textContent=e.message}
}
$("rig-open").onclick=()=>{$("rig-dialog").showModal();reloadRig(true)};
$("rig-save").onclick=async()=>{try{const g=$("rig-gpus").value.trim();
  if(g!=="auto"&&g&&!/^\d+(,\s*\d+)*$/.test(g))throw Error("Indices GPU séparés par des virgules ou auto.");
  await api("/api/rig/config",{name:$("rig-name").value,bind:$("rig-bind").value,base:$("rig-base").value,port:Number($("rig-port").value),role:$("rig-role").value,gpus:g==="auto"?"auto":g?g.split(",").map(Number):[],cpu:$("rig-cpu").checked,ram_gib:Number($("rig-ram").value),vram_gib:Number($("rig-vram").value),cpu_threads:Number($("rig-threads").value),model_root:$("rig-root").value});alert("Configuration enregistrée. Redémarre le rig pour l'appliquer.");await reloadRig(true)
}catch(e){dialogError(e)}};
setInterval(()=>{if($("catalogue-dialog").open){reloadCatalog();reloadHub()}if($("rig-dialog").open)reloadRig()},5000);

// ----- Skills & agents -----
const sk={kind:"skill",offset:0,limit:40,total:0,editing:null,timer:null,searchTimer:null,sources:[]};
const ORIGIN={builtin:"Pack Atlas",user:"Ma création",lib:"GitHub"};
async function loadSkills(){
  const q=new URLSearchParams({kind:sk.kind,q:$("skills-query").value,filter:$("skills-filter").value,avis:$("skills-avis").value,offset:sk.offset,limit:sk.limit});
  const r=await api("/api/skills?"+q);sk.total=r.total;
  const c=r.counts;$("skills-n-skill").textContent="("+c.skill.enabled+"/"+c.skill.total+")";$("skills-n-agent").textContent="("+c.agent.enabled+"/"+c.agent.total+")";
  $("skills-count").textContent=c.skill.enabled+c.agent.enabled;
  $("skills-summary").textContent=r.total?(r.total.toLocaleString("fr-FR")+" résultat(s), affichage "+(sk.offset+1)+"–"+Math.min(sk.offset+sk.limit,r.total)+"."):"Aucun résultat.";
  if(r.total)$("skills-summary").textContent+=" "+r.on.toLocaleString("fr-FR")+" allumée(s).";
  const what=$("skills-query").value.trim()||$("skills-filter").value!=="all"||$("skills-avis").value?"résultats":sk.kind+"s",many=" ("+r.total.toLocaleString("fr-FR")+" "+what+")";
  $("skills-all").textContent="Tout sélectionner"+many;$("skills-none").textContent="Tout désélectionner"+many;
  $("skills-all").disabled=r.on===r.total;$("skills-none").disabled=!r.on;$("skills-undo").classList.toggle("hidden",!r.undo);
  review.buttons(r,many);
  $("skills-prev").disabled=sk.offset===0;$("skills-next").disabled=sk.offset+sk.limit>=r.total;
  const list=$("skills-list");list.replaceChildren();
  for(const it of r.items){
    const row=el("div","note-item skill-item");
    const box=el("input");box.type="checkbox";box.checked=it.enabled;box.title=it.enabled?"Désactiver":"Activer";
    box.addEventListener("change",async()=>{try{await api("/api/skills/toggle",{id:it.id,enabled:box.checked});await loadSkills()}catch(e){box.checked=!box.checked;dialogError(e)}});
    const text=el("div");text.append(el("strong","",it.name),el("small","desc",it.description));
    const badges=el("div","badges");badges.append(el("span","pill"+(it.origin==="lib"?" off":""),ORIGIN[it.origin]));
    if(it.origin==="lib")badges.append(el("span","pill off",it.source),el("span","pill off",it.license));
    if(it.category)badges.append(el("span","pill",it.category));
    if(it.relecture)badges.append(review.pill(it.relecture));
    if(it.scripts)badges.append(el("span","pill off","scripts d'origine non importés"));
    if(it.bilan&&(it.bilan.choisie||it.bilan.bons||it.bilan.mauvais))badges.append(el("span","pill off",skillChoice.record(it.bilan)));
    if(it.relecture)text.append(el("small","desc",review.words(it.relecture)));
    text.append(badges);
    row.append(box,text,button("Voir",()=>viewSkill(it.id)));
    if(it.editable){if(it.kind==="skill")row.append(button("Améliorer",async()=>{try{await api("/api/skills/evolution/improve",{id:it.id});await loadEvolution()}catch(e){dialogError(e)}}));
      if(it.kind==="skill"){const b=button("Variantes",()=>showVariants(it));b.title="Les essais d'amélioration gardés, avec leurs notes";row.append(b)}
      row.append(button("Versions",()=>showVersions(it)));
      row.append(button("Modifier",()=>editSkill(it.id)),button("Supprimer",async()=>{if(!confirm("Mettre « "+it.name+" » à la corbeille ?"))return;try{await api("/api/skills/delete",{id:it.id});await loadSkills()}catch(e){dialogError(e)}}))}
    else row.append(button("Copier pour modifier",async()=>{try{const n=await api("/api/skills/copy",{id:it.id});$("skills-filter").value="user";$("skills-avis").value="";sk.offset=0;await loadSkills();editSkill(n.id)}catch(e){dialogError(e)}}));
    list.append(row);
  }
}
async function skillsBulk(enabled,avis=$("skills-avis").value){
  const body={kind:sk.kind,q:$("skills-query").value,filter:$("skills-filter").value,avis,enabled};
  for(const id of ["skills-all","skills-none"])$(id).disabled=true;
  try{let r=await api("/api/skills/all",body);
    if(r.confirm&&confirm("Allumer "+r.count.toLocaleString("fr-FR")+" fiches, dont "+r.imported.toLocaleString("fr-FR")+" importées"+(avis==="conseillee"?", conseillées par ton IA. Son avis peut être faux.":" que tu n'as pas relues ?")+"\n\nAtlas pourra les choisir. Il n'en prend que quelques-unes par message, et aucun programme n'est lancé."))r=await api("/api/skills/all",{...body,confirm:true});
    sk.offset=0;await loadSkills();if(r.changed!==undefined)$("skills-summary").textContent=r.changed.toLocaleString("fr-FR")+" fiche(s) "+(enabled?"allumée(s)":"éteinte(s)")+". "+$("skills-summary").textContent;
  }catch(e){dialogError(e);loadSkills().catch(()=>{})}
}
$("skills-all").addEventListener("click",()=>skillsBulk(true));$("skills-none").addEventListener("click",()=>skillsBulk(false));
$("skills-undo").addEventListener("click",async()=>{try{await api("/api/skills/undo",{});await loadSkills()}catch(e){dialogError(e)}});
/** v0.75.1 : état et barre de la relecture et de l'index, dans leur écran et en haut du chat, comme pour la sauvegarde. */
const suivi={
  after:[],shown:{},last:null,
  TITLE:{telechargement:"Téléchargement du modèle",bloquee:"Bloqué",pause:"En pause",travail:"En cours",attente:"Démarrage",terminee:"Terminé",arretee:"Arrêté"},
  active(r){return ["telechargement","bloquee","pause","travail","attente"].includes(r.state)},
  /** {titre, texte, barre} ; une barre sans valeur défile, parce qu'Atlas ne sait pas encore où il en est. */
  view(kind,r){
    const n=x=>x.toLocaleString("fr-FR"),index=kind==="index",p=r.total?100*r.done/r.total:null,share=p===null?"":p.toLocaleString("fr-FR",{maximumFractionDigits:p<10?1:0})+" %";
    const eta=!r.eta?"":r.eta<90?"moins de 2 min":r.eta<5400?Math.round(r.eta/60)+" min":r.eta<172800?Math.round(r.eta/3600)+" h":Math.round(r.eta/86400)+" jours";
    const count=r.total?n(r.done)+" / "+n(r.total)+" textes · "+share:"",parts=[];
    if(r.state==="telechargement")return {title:"Index de la mémoire · "+this.TITLE[r.state],text:(r.download||0)+" % · L'index démarre tout seul après.",value:r.download||null};
    if(r.state==="bloquee")parts.push(r.blocked==="arret"?"« Tout arrêter » est actif. Appuie sur « Reprendre » pour continuer.":"« Indépendance stricte » coupe l'IA locale. Atlas continuera dans un autre mode.");
    else if(r.message)parts.push(r.message.replace(/^En pause\s*[.:]\s*/,"").replace(/^./,x=>x.toUpperCase()));
    else if(r.state==="travail")parts.push(r.current?"Lecture de « "+r.current+" »":"Préparation");
    if(r.state!=="arretee")parts.push(count);
    if(r.state==="travail"){
      if(eta)parts.push("encore environ "+eta);
      else if(!r.done&&!index&&!r.message)parts.push("le premier avis est le plus long : ton IA se charge");
    }
    if(r.errors)parts.push(n(r.errors)+(index?" en échec":" sans avis"));
    return {title:(index?"Index de la mémoire":"Relecture")+(r.state?" · "+(r.state==="travail"&&r.message?"En attente":this.TITLE[r.state]):""),text:parts.filter(Boolean).join(" · "),value:r.state==="terminee"?100:r.state==="arretee"?0:p};
  },
  fill(id,v){
    $(id+"title").textContent=v.title;$(id+"text").textContent=v.text;const bar=$(id+"bar");if(v.value===null)bar.removeAttribute("value");else bar.value=v.value;
  },
  /** L'état dans l'écran lui-même. */
  draw(id,kind,r,text){
    const v=this.view(kind,r);$(id+"-job").classList.toggle("hidden",!r.state&&!r.message);
    $(id+"-title").textContent=v.title;$(text).textContent=v.text;const bar=$(id+"-bar");bar.classList.toggle("hidden",!r.state||r.state==="arretee");if(v.value===null)bar.removeAttribute("value");else bar.value=v.value;
    const box=$(id+"-blocked");box.classList.toggle("hidden",!r.blocked);
    if(r.blocked){
      box.querySelector("span").textContent=r.blocked==="arret"?"« Tout arrêter » est actif : rien ne peut démarrer ici tant que tu n'as pas appuyé sur « Reprendre ».":"« Indépendance stricte » est active : elle coupe l'IA locale. Change de mode dans « Intelligence évolutive ».";
      box.querySelector("button").classList.toggle("hidden",r.blocked!=="arret");
    }
  },
  async resume(){await api("/api/resume-all",{});await refreshStatus();await this.load();for(const f of this.after)f()},
  /** Avant un départ : si tout est arrêté, le dire et proposer de reprendre au lieu de refuser. */
  async ready(what){
    if((await api("/api/suivi")).relecture.blocked!=="arret")return true;
    if(!confirm("« Tout arrêter » est actif : rien ne peut démarrer.\n\nReprendre maintenant, puis "+what+" ? Ce qui était coupé repart aussi, comme tes apprentissages."))return false;
    await this.resume();return true;
  },
  /** Bandeau en haut du chat. L'index qui se met à jour pour quelques textes ne dérange pas. */
  banner(id,kind,r){
    const key="atlas-suivi-"+kind,on=this.active(r)&&(kind!=="index"||r.state==="telechargement"||r.left>=20||this.shown[id]);
    if(!this.active(r))localStorage.removeItem(key);
    if(on&&localStorage.getItem(key)!=="1")this.shown[id]=true;
    if(!r.state)this.shown[id]=false;
    $(id+"-chat-banner").classList.toggle("hidden",!this.shown[id]);
    if(this.shown[id])this.fill(id+"-chat-",this.view(kind,r));
  },
  /** Mémoire et disque, regardés à côté : le travail part sans attendre la réponse. */
  check(id,kind){
    const p=$(id+"-warn");p.classList.add("hidden");
    api("/api/suivi/controle?quoi="+kind).then(r=>{p.textContent=r.texte;p.classList.toggle("hidden",!r.texte)}).catch(()=>{});
  },
  started(kind){localStorage.removeItem("atlas-suivi-"+kind);return this.load()},
  async load(){const r=this.last=await api("/api/suivi");this.banner("reread","relecture",r.relecture);this.banner("sense","index",r.index)}
};
for(const [id,kind,place] of [["reread","relecture","reread"],["sense","index","sense"]]){
  $(id+"-chat-open").onclick=()=>{$("memory-open").click();setTimeout(()=>$(place).scrollIntoView({block:"start"}),100)};
  $(id+"-chat-hide").onclick=()=>{suivi.shown[id]=false;if(suivi.last&&suivi.active(suivi.last[kind]))localStorage.setItem("atlas-suivi-"+kind,"1");$(id+"-chat-banner").classList.add("hidden")};
}
for(const id of ["reread","sense","review"])$(id+"-blocked").querySelector("button").onclick=()=>suivi.resume().catch(dialogError);
suivi.load().catch(()=>{});setInterval(()=>suivi.load().catch(()=>{}),3000);
// v0.73.0 : relecture en masse. L'IA locale donne un avis, la personne décide.
const review={
  AVIS:{conseillee:["Conseillée","pill tested"],verifier:["À vérifier","pill off"],deconseillee:["Déconseillée","pill warn"]},seen:"",last:0,timer:null,
  pill(v){const p=el("span",this.AVIS[v.avis][1],this.AVIS[v.avis][0]);p.title="Avis de « "+v.ia+" », le "+new Date(v.date*1000).toLocaleDateString("fr-FR")+". Il peut se tromper";return p},
  words(v){return [v.resume,v.raison,v.alertes.length?"Attention, ce texte "+v.alertes.join(" ; ")+".":""].filter(Boolean).join(" ")},
  full(v){return this.AVIS[v.avis][0]+", selon « "+v.ia+" », le "+new Date(v.date*1000).toLocaleString("fr-FR")+". "+this.words(v)+(v.partiel?" Fiche très longue : seuls le début et la fin ont été lus.":"")},
  buttons(r,many){
    const n=x=>x.toLocaleString("fr-FR"),good=r.avis.conseillee.total-r.avis.conseillee.enabled,bad=r.avis.deconseillee.enabled;
    $("review-start").textContent="Faire relire"+many;$("review-start").disabled=!r.total;
    $("review-on").textContent="Allumer les conseillées ("+n(good)+")";$("review-on").classList.toggle("hidden",!good);
    $("review-off").textContent="Éteindre les déconseillées ("+n(bad)+")";$("review-off").classList.toggle("hidden",!bad);
  },
  show(r){
    const busy=r.left>0;
    suivi.draw("review","relecture",r,"review-state");
    for(const id of ["review-pause","review-stop"])$(id).classList.toggle("hidden",!busy);
    $("review-pause").textContent=r.paused?"Reprendre":"Pause";$("review-pause").dataset.on=r.paused?"1":"";
    const mark=r.done+"/"+r.left;if(!this.seen)this.seen=mark;
    if(mark!==this.seen&&(!busy||Date.now()-this.last>15000)){this.seen=mark;this.last=Date.now();loadSkills().catch(()=>{})}     // la liste ne bouge pas à chaque fiche
  },
  async load(){this.show(await api("/api/skills/relecture"))},
  async start(redo=false){
    const body={kind:sk.kind,q:$("skills-query").value,filter:$("skills-filter").value,avis:$("skills-avis").value,redo};
    try{if(!await suivi.ready("faire relire"))return}catch(e){return dialogError(e)}
    if(!redo&&sk.total>100&&!confirm("Faire relire "+sk.total.toLocaleString("fr-FR")+" fiches par ton IA locale ?\n\nLes fiches allumées passent en premier, et celles qui ont déjà un avis sont sautées. Cela peut durer des heures : tu peux continuer à discuter, mettre en pause ou fermer Atlas."))return;
    $("review-start").disabled=true;suivi.check("review","relecture");
    try{const r=await api("/api/skills/relecture/start",body);
      if(!r.added&&r.already&&!redo&&confirm("Ces fiches ont déjà un avis. Les faire relire de nouveau ?"))return await this.start(true);
      await this.load();suivi.started("relecture")}catch(e){dialogError(e)}finally{$("review-start").disabled=!sk.total}
  }
};
suivi.after.push(()=>{if($("skills-dialog").open)review.load().catch(()=>{})});
$("review-start").addEventListener("click",()=>review.start());
$("review-pause").addEventListener("click",async()=>{try{review.show(await api("/api/skills/relecture/pause",{paused:!$("review-pause").dataset.on}))}catch(e){dialogError(e)}});
$("review-stop").addEventListener("click",async()=>{try{review.show(await api("/api/skills/relecture/stop",{}))}catch(e){dialogError(e)}});
$("review-on").addEventListener("click",()=>skillsBulk(true,"conseillee"));$("review-off").addEventListener("click",()=>skillsBulk(false,"deconseillee"));
$("skills-open").addEventListener("click",()=>{review.load().catch(()=>{});clearInterval(review.timer);review.timer=setInterval(()=>{if(!$("skills-dialog").open){clearInterval(review.timer);return}review.load().catch(()=>{})},2500)});
async function viewSkill(id){
  try{const it=await api("/api/skills/item?id="+encodeURIComponent(id));
    $("skill-view-title").textContent=it.name;
    $("skill-view-meta").textContent=ORIGIN[it.origin]+" · "+it.source+" · licence : "+it.license+(it.url?" · "+it.url:"");
    $("skill-view-review").textContent=it.relecture?review.full(it.relecture):"";
    $("skill-view-text").textContent=it.text;$("skill-view").classList.remove("hidden");$("skill-view").scrollIntoView({behavior:"smooth"})}catch(e){dialogError(e)}
}
$("skill-view-close").addEventListener("click",()=>$("skill-view").classList.add("hidden"));
function setSkillTab(){for(const k of ["skill","agent"])$("skills-tab-"+k).className=k===sk.kind?"primary":"secondary"}
for(const k of ["skill","agent"])$("skills-tab-"+k).addEventListener("click",()=>{sk.kind=k;sk.offset=0;setSkillTab();loadSkills().catch(dialogError)});
$("skills-query").addEventListener("input",()=>{clearTimeout(sk.searchTimer);sk.searchTimer=setTimeout(()=>{sk.offset=0;loadSkills().catch(dialogError)},250)});
for(const id of ["skills-filter","skills-avis"])$(id).addEventListener("change",()=>{sk.offset=0;loadSkills().catch(dialogError)});
$("skills-prev").addEventListener("click",()=>{sk.offset=Math.max(0,sk.offset-sk.limit);loadSkills().catch(dialogError)});
$("skills-next").addEventListener("click",()=>{sk.offset+=sk.limit;loadSkills().catch(dialogError)});
$("skills-reload").addEventListener("click",async()=>{try{await api("/api/skills/reload",{});await loadSkills()}catch(e){dialogError(e)}});
$("skills-local-pick").onclick=()=>chooseVaultFolder($("skills-local-path"),$("skills-local-pick"));
$("skills-local-run").onclick=async()=>{const b=$("skills-local-run");b.disabled=true;try{const r=await api("/api/skills/import/local",{directory:$("skills-local-path").value,kind:$("skills-local-kind").value});$("skills-local-result").textContent=r.imported+" importée(s), "+r.unchanged+" déjà présente(s), "+r.ignored+" ignorée(s). Active uniquement les fiches de confiance.";await loadSkills()}catch(e){dialogError(e)}finally{b.disabled=false}};
async function loadSkillImport(fill=false){
  const r=await api("/api/skills/import");
  if(!r.running&&sk.wasRunning)fill=true;
  $("skills-import-state").textContent=r.running?"Import en cours":r.auto_update?"Auto":"Manuel";$("skills-import-state").classList.toggle("off",!r.running&&!r.auto_update);
  $("skills-import-run").disabled=r.running;
  $("skills-import-message").textContent=r.message+(r.last_run?" Dernier import : "+new Date(r.last_run*1000).toLocaleString("fr-FR")+".":"");
  if(fill){$("skills-auto").checked=r.auto_update;$("skills-interval").value=r.interval_days}
  sk.sources=r.sources;const list=$("skills-sources");
  if(fill||!list.childElementCount){list.replaceChildren();
    for(const s of r.sources){
      const row=el("label","source-row");const box=el("input");box.type="checkbox";box.checked=s.enabled;box.dataset.repo=s.repo;
      const t=el("div");t.append(el("strong","",s.repo+" "),el("small","",s.about+" · "+s.license));
      const res=s.result;t.append(el("small","",res?(res.error?" · erreur : "+res.error:" · "+res.skills+" skills, "+res.agents+" agents"):""));
      row.append(box,t);
      if(s.extra)row.append(button("Retirer",async ev=>{ev.preventDefault();try{await api("/api/skills/import/config",{remove:s.repo});await loadSkillImport(true)}catch(e){dialogError(e)}}));
      list.append(row);
    }
  }
  if(fill&&sk.wasRunning)loadSkills().catch(()=>{});
  sk.wasRunning=r.running;
}
function skillSourcesState(){const o={};for(const b of $("skills-sources").querySelectorAll("input[data-repo]"))o[b.dataset.repo]=b.checked;return o}
$("skills-import-save").addEventListener("click",async()=>{
  try{const data={auto_update:$("skills-auto").checked,interval_days:Number($("skills-interval").value),sources:skillSourcesState()};
    const add=$("skills-add-repo").value.trim();if(add)data.add=add;
    await api("/api/skills/import/config",data);$("skills-add-repo").value="";await loadSkillImport(true)}catch(e){dialogError(e)}
});
$("skills-import-run").addEventListener("click",async()=>{
  try{await api("/api/skills/import/config",{sources:skillSourcesState()});await api("/api/skills/import/run",{});await loadSkillImport()}catch(e){dialogError(e)}
});
$("skills-open").addEventListener("click",()=>{
  $("skills-dialog").showModal();setSkillTab();loadSkills().catch(dialogError);loadSkillImport(true).catch(dialogError);
  clearInterval(sk.timer);sk.timer=setInterval(()=>{if(!$("skills-dialog").open){clearInterval(sk.timer);return}loadSkillImport().catch(()=>{})},3000);
});
api("/api/skills?limit=1").then(r=>{$("skills-count").textContent=r.counts.skill.enabled+r.counts.agent.enabled}).catch(()=>{});

// ----- Lot 2 : choix automatique et propositions par projet -----
async function loadChatAgents(){
  try{const items=[];let r;do{r=await api("/api/skills?kind=agent&filter=enabled&limit=200&offset="+items.length);items.push(...r.items)}while(r.items.length&&items.length<r.total);   // le serveur donne 200 fiches au plus
    const sel=$("chat-agent");const keep=sel.value;
    sel.replaceChildren();const auto=el("option","","Automatique");auto.value="auto";const none=el("option","","Aucun");none.value="none";sel.append(auto,none);
    for(const a of items){const o=el("option","",a.name);o.value=a.id;o.title=a.description;sel.append(o)}
    sel.value=[...sel.options].some(o=>o.value===keep)?keep:"auto"}catch(e){}
}
loadChatAgents();
$("skills-dialog").addEventListener("close",loadChatAgents);
const sug={items:[]};
$("suggest-run").addEventListener("click",async()=>{
  try{const r=await api("/api/skills/suggest",{folder:$("suggest-folder").value});
    $("suggest-detected").textContent=r.detected.length?"Détecté : "+r.detected.join(", "):"Aucun type de projet reconnu : seules les bases sont proposées.";
    const list=$("suggest-list");list.replaceChildren();sug.items=[...r.agents,...r.skills];
    for(const it of sug.items){const row=el("label","source-row");const box=el("input");box.type="checkbox";box.checked=!it.enabled;box.disabled=it.enabled;box.dataset.id=it.id;
      const t=el("div");t.append(el("strong","",(it.kind==="agent"?"Agent · ":"Skill · ")+it.name+" "),el("small","",(it.enabled?"déjà activé · ":"")+it.reason+" · "+it.description.slice(0,140)));
      row.append(box,t);list.append(row)}
    $("suggest-apply").disabled=!sug.items.some(i=>!i.enabled)}catch(e){dialogError(e)}
});
$("suggest-apply").addEventListener("click",async()=>{
  const ids=[...$("suggest-list").querySelectorAll("input[data-id]")].filter(b=>b.checked&&!b.disabled).map(b=>b.dataset.id);
  if(!ids.length)return;
  try{await api("/api/skills/enable",{ids,enabled:true});$("suggest-detected").textContent=ids.length+" élément(s) activé(s).";$("suggest-apply").disabled=true;await loadSkills()}catch(e){dialogError(e)}
});
async function loadSelectConfig(){try{const c=await api("/api/skills/select/config");$("select-max").value=c.max_skills;$("select-embed").value=c.embed_model}catch(e){}}
$("skills-open").addEventListener("click",loadSelectConfig);
$("select-save").addEventListener("click",async()=>{try{await api("/api/skills/select/config",{max_skills:Number($("select-max").value),embed_model:$("select-embed").value});$("select-result").textContent="Réglages enregistrés."}catch(e){dialogError(e)}});
$("select-preview").addEventListener("click",async()=>{
  try{const text=$("select-try").value,r=await api("/api/skills/preview",{text,agent:"auto"}),list=$("select-rows");
    $("select-result").textContent="Agent : "+(r.agent?r.agent.name:"aucun")+" · Skills : "+(r.skills.length?r.skills.map(s=>s.name).join(", "):"aucun");
    list.replaceChildren(...[...(r.agent?[r.agent]:[]),...r.skills].map(x=>skillChoice.row(x,text)));
    if(r.others.length){const more=el("details");more.append(el("summary","","Pas choisies, mais proches ("+r.others.length+")"),...r.others.map(x=>skillChoice.row(x,text)));list.append(more)}}catch(e){dialogError(e)}
});
/** Avis sur les fiches choisies : c'est ce qui apprend à Atlas à mieux choisir. */
const skillChoice={
  record(b){return !b?"":[b.choisie?"choisie "+b.choisie+" fois":"",b.bons||b.mauvais?b.bons+(b.bons>1?" bons":" bon")+" choix, "+b.mauvais+" mauvais":"pas encore d'avis"].filter(Boolean).join(" · ")},
  row(x,text,chat=0){
    const row=el("div","source-row"),t=el("div"),small=el("small","",[x.pourquoi,this.record(x.bilan)].filter(Boolean).join(" · ")),pair=el("span","button-row");
    t.append(el("strong","",(x.kind==="agent"?"Agent · ":"Skill · ")+x.name+" "),small);let mine=x.avis??null;
    const mark=()=>{for(const b of pair.children)b.setAttribute("aria-pressed",String(mine===(b.dataset.ok==="1")))};
    for(const [ok,label,tip] of [[true,"Bon choix","Pour une demande proche, Atlas prendra cette fiche en premier"],[false,"Mauvais choix","Pour une demande proche, Atlas ne prendra plus cette fiche"]]){
      const b=button(label,async()=>{const next=mine===ok?null:ok;try{const r=await api("/api/skills/avis",{text,id:x.id,ok:next,chat});mine=next;mark();small.textContent=(next===null?"Avis retiré":"C'est noté")+" · "+this.record(r)}catch(e){small.textContent=e.message}},"quiet");
      b.title=tip;b.dataset.ok=ok?"1":"0";pair.append(b)}
    mark();row.append(t,pair);return row},
  line(msg){
    const meta=msg.metadata,box=el("details","meta skill-choice"),names="Skills et agent utilisés : "+meta.skills.map(x=>x.name).join(" · ");
    const i=state.messages.indexOf(msg),asked=state.messages.slice(0,Math.max(0,i)).findLast(m=>m.role==="user");
    if(!asked||!(state.chat>0))return el("p","meta",names);
    const head=el("summary","",names);head.title="Voir pourquoi, et dire si c'était le bon choix";
    box.append(head,...meta.skills.map(x=>this.row(x,stripAttach(asked.content).slice(0,5000),state.chat)));return box}
};
async function loadIndex(){
  const r=await api("/api/skills/index"),n=x=>x.toLocaleString("fr-FR"),c=r.choices;
  $("index-bar").classList.toggle("hidden",!r.running);if(r.running&&r.total){$("index-bar").max=r.total;$("index-bar").value=r.done}
  $("index-state").textContent=r.running?r.message+" "+n(r.done)+" / "+n(r.total)+(r.eta?" · encore environ "+(r.eta<90?r.eta+" s":Math.round(r.eta/60)+" min"):"")+(r.errors?" · "+n(r.errors)+" en échec":"")
    :(r.message?r.message+" ":"")+(r.model?n(r.done)+" fiches sur "+n(r.total)+" indexées par le sens."+(r.built?" Dernier index complet : "+new Date(r.built*1000).toLocaleString("fr-FR")+".":""):"Choix par mots-clés : il marche tout de suite, sans rien installer.");
  for(const id of ["index-start","index-rebuild"])$(id).classList.toggle("hidden",r.running);
  for(const id of ["index-pause","index-stop"])$(id).classList.toggle("hidden",!r.running);
  $("index-pause").textContent=r.paused?"Reprendre":"Pause";$("index-pause").dataset.on=r.paused?"1":"";
  if(!sk.indexSeen){sk.indexSeen=true;$("index-disabled").checked=r.disabled}
  const seen=c.examples+c.reserved;
  $("choices-state").textContent=!seen?"Aucun avis pour l'instant. Donne-en sous une réponse ou après « Voir ce qu'Atlas choisirait »."
    :seen+" avis. "+(c.active?"Le petit réseau aide à choisir : "+c.after+" bons jugements sur "+c.reserved+" avis gardés pour l'examen, contre "+c.before+" sans lui."
    :c.after!==undefined?"Le petit réseau reste en réserve : "+c.after+" bons jugements sur "+c.reserved+", contre "+c.before+" sans lui."
    :"Ils servent déjà pour les demandes proches. Le petit réseau s'essaiera quand il y en aura au moins "+c.needed+", bons et mauvais.");
}
async function indexStart(rebuild){
  const body={rebuild,disabled:$("index-disabled").checked};
  try{const r=await api("/api/skills/index/start",body);
    if(r.need&&confirm("Pour comparer le sens des fiches, Atlas a besoin de la petite IA « "+r.need+" » ("+r.size+"). Elle comprend le français et l'anglais, reste sur ton PC et ne parle pas dans le chat.\n\nLa télécharger maintenant ? L'indexation suivra."))await api("/api/skills/index/start",{...body,download:true});
    await loadIndex();await loadSelectConfig()}catch(e){dialogError(e)}
}
$("index-start").addEventListener("click",()=>indexStart(false));
$("index-rebuild").addEventListener("click",()=>indexStart(true));
$("index-pause").addEventListener("click",async()=>{try{await api("/api/skills/index/pause",{paused:!$("index-pause").dataset.on});await loadIndex()}catch(e){dialogError(e)}});
$("index-stop").addEventListener("click",async()=>{try{await api("/api/skills/index/stop",{});await loadIndex()}catch(e){dialogError(e)}});
$("choices-forget").addEventListener("click",async()=>{if(!confirm("Effacer tous tes avis sur les skills et agents ?"))return;try{await api("/api/skills/avis/oublier",{});await loadIndex();await loadSkills()}catch(e){dialogError(e)}});
$("skills-open").addEventListener("click",()=>{loadIndex().catch(()=>{});clearInterval(sk.indexTimer);sk.indexTimer=setInterval(()=>{if(!$("skills-dialog").open){clearInterval(sk.indexTimer);return}loadIndex().catch(()=>{})},2000)});

// ----- Lot 3 : bibliothèques approuvées -----
async function loadPackages(){try{const r=await api("/api/packages");for(const k of ["python","javascript"])$("packages-"+k).value=r[k].approved.join("\n")}catch(e){}}
$("studio-packages-box").addEventListener("toggle",()=>{if($("studio-packages-box").open)loadPackages()});
$("packages-save").addEventListener("click",async()=>{
  try{const cur=await api("/api/packages");
    for(const k of ["python","javascript"]){const want=$("packages-"+k).value.split("\n").map(x=>x.trim()).filter(Boolean);
      const gone=cur[k].approved.filter(x=>!want.map(w=>w.toLowerCase()).includes(x));
      if(want.length)await api("/api/packages/approve",{runtime:k,names:want});
      if(gone.length)await api("/api/packages/approve",{runtime:k,names:gone,approved:false})}
    await loadPackages();$("packages-feedback").textContent="Approbations enregistrées."}catch(e){dialogError(e)}
});

// ----- Lot 3 : pack documentation hors ligne -----
const DOCS_PACK={"Python":["Bibliothèque standard Python","docs.python.org"],"JavaScript":["Référence JavaScript MDN","developer.mozilla.org"],
  "TypeScript":["Manuel TypeScript","www.typescriptlang.org"],"Rust":["Bibliothèque standard Rust","doc.rust-lang.org"],"Go":["Bibliothèque standard Go","pkg.go.dev"],
  "Java":["API Java SE 21","docs.oracle.com"],"C / C++":["Référence C et C++","en.cppreference.com"],"C#":["Documentation C# .NET","learn.microsoft.com"],
  "PHP":["Manuel PHP","www.php.net"],"Ruby":["Documentation Ruby","ruby-doc.org"],"Dart / Flutter":["Documentation Dart","dart.dev"],"Swift":["Documentation Swift","www.swift.org"],
  "Kotlin":["Documentation Kotlin","kotlinlang.org"],"Julia":["Manuel Julia","docs.julialang.org"],"Elixir":["Documentation Elixir","hexdocs.pm"],"R":["Manuel R","cran.r-project.org"],
  "Haskell":["Bibliothèque de base Haskell","hackage.haskell.org"],"Godot":["Documentation Godot GDScript","docs.godotengine.org"],"SQL / PostgreSQL":["Documentation PostgreSQL","www.postgresql.org"]};
for(const name of Object.keys(DOCS_PACK)){const l=el("label","memory-toggle");const b=el("input");b.type="checkbox";b.value=name;l.append(b,document.createTextNode(" "+name));$("docs-pack").append(l)}
$("docs-pack-fill").addEventListener("click",()=>{
  const picked=[...$("docs-pack").querySelectorAll("input:checked")].map(b=>b.value);
  if(!picked.length)return;
  $("learning-topics").value=picked.map(k=>DOCS_PACK[k][0]).join("\n");
  $("learning-domains").value=[...new Set(picked.map(k=>DOCS_PACK[k][1]))].join("\n");learningCounts();
});

// ----- v0.13.0 : Direction d'Atlas -----
const direction={objectives:[],rules:[]};
function directionRow(kind,item,i){
  const list=direction[kind],row=el("div","direction-row"),rule=kind==="rules",name=rule?"la règle":"l'objectif";
  const input=el("input");input.value=item.text;input.maxLength=300;input.setAttribute("aria-label",(rule?"Règle ":"Objectif ")+(i+1));
  input.placeholder=rule?"Ex. Me donner un exemple concret":"Ex. Créer un jeu de plateforme sous Unity";
  input.addEventListener("input",()=>{item.text=input.value;directionDirty()});
  const select=el("select");select.setAttribute("aria-label",rule?"Type de règle":"État de l'objectif");
  for(const [v,t] of rule?[["toujours","Toujours"],["jamais","Jamais"]]:[["a_faire","À faire"],["en_cours","En cours"],["atteint","Atteint"]]){const o=el("option","",t);o.value=v;select.append(o)}
  select.value=rule?item.kind:item.state;
  select.addEventListener("change",()=>{item[rule?"kind":"state"]=select.value;directionDirty()});
  if(rule){
    const on=el("input");on.type="checkbox";on.checked=item.on;on.setAttribute("aria-label","Règle active");
    on.addEventListener("change",()=>{item.on=on.checked;row.classList.toggle("off",!on.checked);directionDirty()});
    row.classList.toggle("off",!item.on);row.append(on,select,input);
  }else{
    const up=button("↑",()=>{list.splice(i-1,0,...list.splice(i,1));directionList(kind);directionDirty()},"secondary");
    up.disabled=!i;up.setAttribute("aria-label","Monter l'objectif");row.append(up,select,input);
  }
  const del=button("×",()=>{list.splice(i,1);directionList(kind);directionDirty()},"secondary");del.setAttribute("aria-label","Supprimer "+name);
  row.append(del);
  const m=!rule&&direction.measures?.[item.text];
  if(m)row.append(el("small","direction-measure","Dernier examen : "+m.good+" sur "+m.asked+(m.asked<5?" (peu de questions)":m.good/m.asked>=0.8&&item.state!=="atteint"?" · tu peux le passer en « Atteint »":"")));
  return row;
}
function directionList(kind){
  const box=$("direction-"+kind);box.replaceChildren(...direction[kind].map((x,i)=>directionRow(kind,x,i)));
  if(!direction[kind].length)box.append(el("p","hint",kind==="rules"?"Aucune règle.":"Aucun objectif."));
}
function directionDirty(){$("direction-feedback").textContent="Modifications non enregistrées."}
function directionData(){
  return {enabled:$("direction-enabled").checked,mission:$("direction-mission").value,objectives:direction.objectives,rules:direction.rules,
    tone:$("direction-tone").value,length:$("direction-length").value,frankness:$("direction-frankness").value,
    autonomy:$("direction-autonomy").value,online:$("direction-online").checked};
}
function directionShow(r){
  const d=r.direction;direction.objectives=d.objectives;direction.rules=d.rules;direction.measures=r.measures;
  $("direction-enabled").checked=d.enabled;$("direction-online").checked=d.online;$("direction-mission").value=d.mission;
  for(const k of ["tone","length","frankness","autonomy"])$("direction-"+k).value=d[k];
  directionList("objectives");directionList("rules");
  $("direction-feedback").textContent=r.left_out?"Trop de texte : "+r.left_out+" élément(s) ne seront pas transmis. Raccourcis ou suspends des règles.":"";
  const box=$("direction-versions");box.replaceChildren();
  if(!r.versions.length)box.append(el("p","hint","Aucune version enregistrée."));
  for(const v of r.versions){
    const row=el("div","note-item"),t=el("div");t.append(el("strong","",new Date(v.created*1000).toLocaleString("fr-FR",{dateStyle:"short",timeStyle:"short"})),el("small","",v.note));
    row.append(t,v.current?el("span","pill","En service"):button("Revenir",async()=>{
      if($("direction-feedback").textContent.startsWith("Modifications")&&!confirm("Tes modifications non enregistrées seront perdues. Continuer ?"))return;
      try{directionShow(await api("/api/direction/restore",{id:v.id}));$("direction-feedback").textContent="Ancienne version remise en service."}catch(e){dialogError(e)}},"secondary"));
    box.append(row);
  }
}
$("direction-open").addEventListener("click",async()=>{try{directionShow(await api("/api/direction"));$("direction-result").classList.add("hidden");$("direction-test-state").textContent="";$("direction-dialog").showModal()}catch(e){popError(e)}});
$("direction-add-objective").addEventListener("click",()=>{direction.objectives.push({text:"",state:"a_faire"});directionList("objectives");$("direction-objectives").lastChild.querySelector("input").focus()});
$("direction-add-rule").addEventListener("click",()=>{direction.rules.push({kind:"toujours",text:"",on:true});directionList("rules");$("direction-rules").lastChild.querySelector("input:not([type=checkbox])").focus()});
for(const k of ["enabled","online","mission","tone","length","frankness","autonomy"])$("direction-"+k).addEventListener("input",directionDirty);
$("direction-save").addEventListener("click",async()=>{const b=$("direction-save");b.disabled=true;
  try{const r=await api("/api/direction/save",directionData());directionShow(r);if(!r.left_out)$("direction-feedback").textContent="Enregistré. Atlas l'applique dès la prochaine réponse."}catch(e){dialogError(e)}finally{b.disabled=false}});
$("direction-test").addEventListener("click",async()=>{const b=$("direction-test"),box=$("direction-result");b.disabled=true;box.classList.add("hidden");
  $("direction-test-state").textContent="L'IA locale répond deux fois : cela peut prendre quelques minutes…";
  try{const r=await api("/api/direction/test",{question:$("direction-question").value,direction:directionData(),model:$("model").value||"auto"});
    box.replaceChildren(...[["Sans ta direction",r.without],["Avec ta direction",r.with]].map(([t,x])=>{const c=el("div");c.append(el("strong","",t),el("p","",x));return c}));
    box.classList.remove("hidden");$("direction-test-state").textContent="Réponses de "+r.model+"."}
  catch(e){$("direction-test-state").textContent="";dialogError(e)}finally{b.disabled=false}});
$("direction-question").addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();$("direction-test").click()}});

// ----- v0.14.0 : explorateur web -----
const TRIP={en_cours:"En cours",proposee:"Attend ton accord",terminee:"Terminée",arretee:"Arrêtée",refusee:"Refusée",echec:"Échec",interrompue:"Interrompue"};
let explorerTimer=0;
/** Fiche et skill écrits après une exploration, ou pourquoi il n'y en a pas. */
function explorerMade({fiche:f,skill:s},box){
  if(f){const p=el("p","");p.append(el("strong","","Fiche : "),document.createTextNode(f.etat==="ecrite"?f.points+(f.points>1?" points":" point")+" avec "+f.sources+" sources, dont "+f.confirmes+" confirmé"+(f.confirmes>1?"s":"")+" par plusieurs sites."+(f.retires?" "+f.retires+" retiré"+(f.retires>1?"s":"")+", sans preuve dans les pages.":""):f.texte));box.append(p)}
  if(s){const p=el("p","");p.append(el("strong","","Skill : "),document.createTextNode(s.etat==="active"?s.nom+", activé.":s.texte));box.append(p);
    if(s.etat!=="non")box.append(button(s.etat==="active"?"Voir mes skills":"Lire et accepter",()=>{$("explorer-dialog").close();$("skills-open").click()},"secondary"))}
}
function explorerTrip(t){
  const box=el("details","explorer-trip"),head=el("summary"),kept=t.pages.filter(p=>p.result==="note gardée").length;
  box.dataset.id=t.id;box.open=t.state==="proposee"||t.state==="en_cours";
  head.append(el("strong","",t.topic),el("span","pill"+(t.state==="echec"?" warn":t.state==="terminee"?"":" off"),TRIP[t.state]||t.state));
  box.append(head,el("small","",new Date(t.created*1000).toLocaleString("fr-FR",{dateStyle:"short",timeStyle:"short"})+(t.pages.length?" · "+kept+" note(s) pour "+t.pages.length+" page(s)":"")));
  if(t.why)box.append(el("p","","Pourquoi : "+t.why));
  if(t.queries.length)box.append(el("p","","Recherches : "+t.queries.join(" · ")));
  if(t.state==="proposee"){
    const row=el("div","button-row"),answer=ok=>async()=>{try{explorerShow(await api("/api/explorer/answer",{id:t.id,accept:ok}))}catch(e){dialogError(e)}};
    row.append(button("Accepter",answer(true),"primary"),button("Refuser",answer(false),"secondary"));box.append(row);
  }
  if(t.error)box.append(el("p","",t.error));
  if(t.summary)box.append(el("p","","À retenir : "+t.summary));
  explorerMade(t.made||{},box);
  if(t.questions.length)box.append(el("p","","Questions à approfondir : "+t.questions.join(" ")));
  if(t.pages.length){
    const list=el("ul","explorer-pages");
    for(const p of t.pages){const li=el("li"),a=el("a","",p.title);if(p.url.startsWith("https://")){a.href=p.url;a.target="_blank";a.rel="noopener noreferrer"}
      li.append(a,el("small",""," "+(p.result||"lecture en cours")+(p.license?" · licence libre ("+p.license+")":"")));list.append(li)}
    box.append(list);
  }
  return box;
}
function explorerShow(r,fill=false){
  const c=r.config;$("explorer-state").textContent=r.running?"En cours":c.enabled?"Programmé":"Arrêté";$("explorer-state").classList.toggle("off",!r.running&&!c.enabled);
  $("explorer-topics").textContent=r.topics.length?"Prochains sujets : "+r.topics.slice(0,3).join(" · "):"Aucun sujet : écris un objectif dans « Direction d'Atlas », ou un sujet ci-dessous.";
  $("explorer-start").disabled=r.running;$("explorer-stop").disabled=!r.running;
  $("explorer-message").textContent=r.running?r.message:r.today+" page(s) lue(s) aujourd'hui sur "+c.pages_per_day+"."+(r.next?" Prochain départ possible : "+new Date(Math.max(r.next*1000,Date.now())).toLocaleString("fr-FR",{dateStyle:"short",timeStyle:"short"})+".":"")+(r.message?" "+r.message:"");
  const box=$("explorer-trips"),open=new Map([...box.querySelectorAll("details")].map(d=>[d.dataset.id,d.open]));
  box.replaceChildren(...r.trips.map(explorerTrip));if(!r.trips.length)box.append(el("p","hint","Aucune exploration."));
  box.querySelectorAll("details").forEach(d=>{if(open.has(d.dataset.id))d.open=open.get(d.dataset.id)});
  if(fill){
    $("explorer-enabled").checked=c.enabled;$("explorer-ask").value=c.ask?"1":"0";$("explorer-zone").value=c.zone;$("explorer-craft").value=c.craft;
    for(const [id,k] of [["every","every_hours"],["start-hour","start_hour"],["end-hour","end_hour"],["trip","pages_per_trip"],["day","pages_per_day"]])$("explorer-"+id).value=c[k];
    for(const [id,k] of [["sites","sites"],["blocked","blocked"],["extra","topics"]])$("explorer-"+id).value=c[k].join("\n");
    $("explorer-sites-field").classList.toggle("hidden",c.zone!=="liste");$("explorer-feedback").textContent="";
  }
  clearTimeout(explorerTimer);
  if(r.running&&$("explorer-dialog").open)explorerTimer=setTimeout(()=>loadExplorer().catch(()=>{}),2000);
}
async function loadExplorer(fill=false){explorerShow(await api("/api/explorer"),fill)}
$("explorer-open").addEventListener("click",async()=>{try{$("explorer-dialog").showModal();await loadExplorer(true)}catch(e){dialogError(e)}});
$("explorer-dialog").addEventListener("close",()=>clearTimeout(explorerTimer));
$("explorer-zone").addEventListener("change",()=>$("explorer-sites-field").classList.toggle("hidden",$("explorer-zone").value!=="liste"));
$("explorer-start").addEventListener("click",async()=>{const link=$("explorer-topic").value.trim();
  if(SITE_LINK.test(link)){$("explorer-topic").value="";$("explorer-dialog").close();return openSite(link)}      // une adresse : lire ce site, pas tout le web
  try{explorerShow(await api("/api/explorer/start",{topic:$("explorer-topic").value}));$("explorer-topic").value=""}catch(e){dialogError(e)}});
$("explorer-stop").addEventListener("click",async()=>{try{explorerShow(await api("/api/explorer/stop",{}));$("explorer-message").textContent="Arrêt en cours…"}catch(e){dialogError(e)}});
$("explorer-clear").addEventListener("click",async()=>{if(!confirm("Effacer le journal ? Les notes restent dans la mémoire locale."))return;try{explorerShow(await api("/api/explorer/clear",{}))}catch(e){dialogError(e)}});
$("explorer-save").addEventListener("click",async()=>{try{
  explorerShow(await api("/api/explorer/config",{enabled:$("explorer-enabled").checked,ask:$("explorer-ask").value==="1",zone:$("explorer-zone").value,craft:$("explorer-craft").value,
    sites:$("explorer-sites").value,blocked:$("explorer-blocked").value,topics:$("explorer-extra").value,every_hours:Number($("explorer-every").value),
    start_hour:Number($("explorer-start-hour").value),end_hour:Number($("explorer-end-hour").value),pages_per_trip:Number($("explorer-trip").value),
    pages_per_day:Number($("explorer-day").value)}),true);$("explorer-feedback").textContent="Réglages enregistrés."}catch(e){dialogError(e)}});

// ----- v0.37.0 : apprendre un site entier -----
const SITE_STATE={en_attente:"En attente",en_cours:"En cours",pause:"En pause",terminee:"Terminé",echec:"À reprendre"},SITE_LINK=/^\s*(?:https?:\/\/|www\.)\S+\s*$/i;
let siteTimer=0;
const siteCount=(n,one,many)=>Number(n||0).toLocaleString("fr-FR")+" "+(n>1?many:one);
const siteTime=s=>s<5400?"environ "+Math.max(1,Math.round(s/60))+" min":"environ "+Math.round(s/3600)+" h";
async function siteDo(path,data){try{siteShow(await api("/api/sites/"+path,data));return true}catch(e){dialogError(e);return false}}
function siteCard(s,r){
  const box=el("article","explorer-trip site-card"),head=el("div","site-head"),live=r.running&&r.current===s.id,p=s.pages,read=p.lue||0,left=p.a_lire||0,seen=Object.values(p).reduce((a,b)=>a+b,0)-left;
  box.dataset.id=s.id;
  head.append(el("strong","",s.topic?s.topic+" · "+s.host:s.host+s.prefix),el("span","pill"+(s.state==="echec"?" warn":s.state==="terminee"?"":" off"),SITE_STATE[s.state]||s.state));box.append(head);
  if(s.state!=="terminee"&&seen+left){const bar=el("progress");bar.max=Math.max(1,Math.min(s.max,read+left));bar.value=read;bar.setAttribute("aria-label","Pages apprises");box.append(bar)}
  const facts=[siteCount(read,"page apprise","pages apprises"),siteCount(seen,"page ouverte","pages ouvertes")];
  if(left)facts.push(siteCount(left,"adresse à lire","adresses à lire"));
  if(s.pictures.vue)facts.push(siteCount(s.pictures.vue,"image comprise","images comprises"));
  if(s.pictures.a_voir)facts.push(siteCount(s.pictures.a_voir,"image à regarder","images à regarder"));
  if(s.eta)facts.push("encore "+siteTime(s.eta)+", sans compter les images");
  box.append(el("p","hint",facts.join(" · ")));
  if(live)box.append(el("p","site-now",r.message));
  else if(s.state==="en_cours"||s.state==="en_attente")box.append(el("p","hint",!r.hours?"Hors des heures choisies : la lecture partira toute seule.":r.running?"Son tour viendra après le site en cours.":r.message||"La lecture part dans un instant."));
  if(s.error)box.append(el("p","notice",s.error));
  if(s.limit&&!s.topic)box.append(el("p","hint","La limite de pages est atteinte. « Continuer » lit la suite sans relire le début."));
  if(s.summary){box.append(el("p","",s.summary))}
  for(const [title,rows] of [["Ce qu'Atlas sait maintenant faire",s.skills],["Ce qui manque ou reste incertain",s.gaps]])if(rows.length){const u=el("ul","guide-list");u.append(...rows.map(t=>el("li","",t)));box.append(el("strong","",title),u)}
  if(s.sheets.length){
    const d=el("details"),body=el("div","site-sheets");d.dataset.key="fiches";d.append(el("summary","",siteCount(s.sheets.filter(x=>!x.last).length,"fiche de savoir-faire","fiches de savoir-faire")),body);
    d.addEventListener("toggle",async()=>{if(!d.open||body.childElementCount)return;try{
      body.replaceChildren(...(await api(s.topic?"/api/learning/sheets":"/api/sites/sheets",{id:s.id})).map(x=>{const f=el("details");f.append(el("summary","",x.last?"Conclusion":x.title+(x.provisoire?" · en cours de lecture":"")),el("pre","lesson-text",x.text));return f}))}catch(e){dialogError(e)}});
    box.append(d);
  }
  if(s.recent.length){
    const d=el("details"),list=el("ul","explorer-pages");d.dataset.key="journal";d.append(el("summary","","Dernières pages ouvertes"));
    for(const x of s.recent){const li=el("li"),a=el("a","",x.title||x.url);if(/^https?:\/\//.test(x.url)){a.href=x.url;a.target="_blank";a.rel="noopener noreferrer"}li.append(a,el("small",""," "+x.result+(x.license?" · licence libre ("+x.license+")":"")));list.append(li)}
    d.append(list);box.append(d);
  }
  if(s.topic){           // visite de l'apprentissage web : le prochain cycle la continue tout seul
    if(!live&&s.state!=="en_attente"&&s.state!=="en_cours"){const row=el("div","button-row");row.append(button("Oublier cette visite",async()=>{
      if(!confirm("Oublier « "+s.topic+" » sur "+s.host+" ? Ses notes et ses fiches seront effacées de la mémoire locale."))return;
      try{await api("/api/learning/forget",{id:s.id});await loadLearning()}catch(e){dialogError(e)}},"secondary danger"));box.append(row)}
    return box;
  }
  const row=el("div","button-row"),act=(label,path,cls="secondary")=>{const b=button(label,async()=>{b.disabled=true;await siteDo(path,{id:s.id});b.disabled=false},cls);return b};
  if(live||s.state==="en_cours"||s.state==="en_attente")row.append(act("Mettre en pause","pause"));
  else{
    row.append(act(s.limit?"Continuer":s.state==="terminee"?"Chercher les nouveautés":"Reprendre","resume",s.state==="terminee"&&!s.limit?"secondary":"primary"));
    if(read&&s.state!=="terminee")row.append(act("Faire les fiches maintenant","conclude"));
    row.append(button("Oublier ce site",()=>{if(confirm("Oublier "+s.host+" ? Ses notes et ses fiches seront effacées de la mémoire locale."))siteDo("forget",{id:s.id})},"secondary danger"));
  }
  box.append(row);return box;
}
function siteCards(list,r){
  const cards=new Map([...list.children].map(n=>[n.dataset.id,n]));
  // Une carte inchangée reste en place : une fiche ouverte ne se referme pas pendant la lecture.
  const rows=r.sites.map(s=>{
    const key=JSON.stringify([s,r.running&&r.current===s.id?r.message:"",r.running,r.hours]),old=cards.get(String(s.id));
    if(old&&old.dataset.key===key)return old;
    const card=siteCard(s,r);card.dataset.key=key;
    if(old)for(const d of old.querySelectorAll(":scope > details[open]")){const now=card.querySelector(':scope > details[data-key="'+d.dataset.key+'"]');
      if(now&&d.dataset.key==="fiches"&&now.firstChild.textContent===d.firstChild.textContent)now.replaceWith(d);else if(now)now.open=true}
    return card;
  });
  list.replaceChildren(...rows);
}
function siteShow(r,fill=false){
  const list=$("site-list");
  const eyes=$("site-eyes"),blind=!r.eyes&&r.config.images;eyes.classList.toggle("hidden",!blind);
  if(blind)eyes.replaceChildren("Aucune IA installée ne sait regarder une image : Atlas lira les textes et gardera les schémas pour plus tard. ",button("Installer une IA qui voit",()=>{$("site-dialog").close();$("diag-open").click()},"link-inline"));
  if(!r.sites.length)list.replaceChildren(el("p","hint","Aucun site pour l'instant. Colle une adresse ci-dessus."));
  else siteCards(list,r);
  if(fill){$("site-images").checked=r.config.images;$("site-pages").value=r.config.max_pages;$("site-start-hour").value=r.config.start_hour;$("site-end-hour").value=r.config.end_hour;$("site-feedback").textContent=""}
  clearTimeout(siteTimer);
  if($("site-dialog").open&&(r.running||r.sites.some(s=>s.state==="en_cours"||s.state==="en_attente")))siteTimer=setTimeout(()=>loadSites().catch(()=>{}),3000);
}
async function loadSites(fill=false){siteShow(await api("/api/sites"),fill)}
function sitePart(){
  let where="";try{const v=$("site-url").value.trim(),u=new URL(/^https?:/i.test(v)?v:"https://"+v);where=v?u.hostname.replace(/^www\./,"")+($("site-part").value==="1"?u.pathname.replace(/[^/]*$/,""):""):""}catch{}
  $("site-part-hint").textContent=where?"Atlas ne lira que "+where+($("site-part").value==="1"?" et ce qui est en dessous.":", toutes rubriques comprises. Un lien vers un autre site n'est jamais ouvert."):"Un lien vers un autre site n'est jamais ouvert.";
}
async function openSite(url=""){try{if(!$("site-dialog").open)$("site-dialog").showModal();if(url)$("site-url").value=url;$("site-message").textContent="";sitePart();await loadSites(true)}catch(e){dialogError(e)}}
$("site-open").addEventListener("click",()=>openSite());
$("site-dialog").addEventListener("close",()=>clearTimeout(siteTimer));
$("site-url").addEventListener("input",sitePart);$("site-part").addEventListener("change",sitePart);
$("site-url").addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();$("site-start").click()}});
$("site-start").addEventListener("click",async()=>{const b=$("site-start");b.disabled=true;
  if(await siteDo("add",{url:$("site-url").value,goal:$("site-goal").value,part:$("site-part").value==="1"})){$("site-url").value=$("site-goal").value="";sitePart();$("site-message").textContent="C'est parti. Tu peux fermer cette fenêtre, mais laisse Atlas ouvert."}
  b.disabled=false});
$("site-save").addEventListener("click",async()=>{if(await siteDo("config",{images:$("site-images").checked,max_pages:Number($("site-pages").value),start_hour:Number($("site-start-hour").value),end_hour:Number($("site-end-hour").value)}))$("site-feedback").textContent="Réglages enregistrés."});

// ----- v0.15.0 : mode Professeur -----
const EXERCISE={en_cours:"En cours",deja_su:"Déjà su",apprise:"Appris",examen:"Gardé pour l'examen",a_trancher:"À trancher",ecartee:"Écarté",echec:"Échec"},EXERCISE_KIND={code:"Code",calcul:"Calcul",savoir:"Connaissance"};
let teacherTimer=0;
const teacherAnswer=(title,text)=>{const d=el("div","teacher-answer");d.append(el("strong","",title),el("p","",text));return d};
function teacherItem(t){
  const box=el("details","explorer-trip"),head=el("summary");box.dataset.id=t.id;box.open=t.state==="en_cours";
  head.append(el("strong","",t.question),el("span","pill"+(t.state==="echec"||t.state==="a_trancher"?" warn":["deja_su","apprise","examen"].includes(t.state)?"":" off"),EXERCISE[t.state]||t.state));
  box.append(head,el("small","",[new Date(t.created*1000).toLocaleString("fr-FR",{dateStyle:"short",timeStyle:"short"}),EXERCISE_KIND[t.kind],t.topic,t.proof].filter(Boolean).join(" · ")));
  if(t.why)box.append(el("p","",t.why));
  if(t.mine)box.append(teacherAnswer("Ton IA locale, seule",t.mine));
  for(const a of t.answers)box.append(teacherAnswer(a.label+" ("+a.provider+")",a.text));
  return box;
}
function teacherDecision(t){
  const box=el("div","explorer-trip"),row=el("div","button-row"),own=el("textarea"),area=el("div","hidden");box.dataset.id=t.id;
  const decide=(choice,text)=>async()=>{try{teacherShow(await api("/api/teacher/decide",{id:t.id,choice,text:text?text():""}))}catch(e){dialogError(e)}};
  box.append(el("strong","",t.question),el("p","",t.why));
  if(t.log)box.append(el("pre","teacher-log",t.log));
  t.answers.forEach((a,i)=>{box.append(teacherAnswer(a.label+" ("+a.provider+")",a.text));row.append(button("Garder "+a.label,decide(i),"primary"))});
  own.rows=3;own.placeholder="Écris la bonne réponse";own.setAttribute("aria-label","Ma réponse");
  area.append(own,button("Enseigner ma réponse",decide("moi",()=>own.value),"primary"));
  row.append(button("Écrire ma réponse",()=>{area.classList.remove("hidden");own.focus()},"secondary"),button("Écarter",decide("aucune"),"secondary"));
  box.append(row,area);return box;
}
function teacherBadge(n){$("teacher-count").textContent=n;$("teacher-count").classList.toggle("hidden",!n)}
function teacherShow(r,fill=false){
  const c=r.config;$("teacher-auto").textContent=c.local_only&&c.enabled?"Suspendre autonomie locale":"Activer autonomie locale";$("teacher-auto").dataset.active=c.local_only&&c.enabled?"1":"0";$("teacher-auto").disabled=r.running;$("teacher-state").textContent=r.running?"En cours":c.enabled?"Programmé":"Arrêté";$("teacher-state").classList.toggle("off",!r.running&&!c.enabled);
  $("teacher-obstacle").textContent=r.obstacle||(r.alone?"Tes IA en ligne ont toutes le même créateur : rien ne pourra être confirmé. Ajoute un autre hébergeur dans « IA en ligne ».":"");
  $("teacher-obstacle").classList.toggle("hidden",!$("teacher-obstacle").textContent);
  $("teacher-topics").textContent=r.topics.length?"Prochains sujets : "+r.topics.slice(0,3).join(" · "):"Aucun sujet pour l'instant.";
  $("teacher-start").disabled=r.running;$("teacher-stop").disabled=!r.running;
  $("teacher-message").textContent=r.running?r.message:r.today+" exercice(s) aujourd'hui sur "+c.per_day+"."+(r.next?" Prochaine séance possible : "+new Date(Math.max(r.next*1000,Date.now())).toLocaleString("fr-FR",{dateStyle:"short",timeStyle:"short"})+".":"")+(r.message?" "+r.message:"");
  teacherBadge(r.pending.length);$("teacher-pending-panel").classList.toggle("hidden",!r.pending.length);$("teacher-pending-count").textContent=r.pending.length;
  // Garder les questions déjà affichées : une réponse en cours d'écriture ne doit pas disparaître.
  const kept=new Map([...$("teacher-pending").children].map(n=>[n.dataset.id,n]));
  $("teacher-pending").replaceChildren(...r.pending.map(t=>kept.get(String(t.id))||teacherDecision(t)));
  $("teacher-progress").replaceChildren(...r.progress.map(p=>scoreBar(p.topic,p.known,p.asked,p.known+" réussi(s) seul sur "+p.asked)));
  if(!r.progress.length)$("teacher-progress").append(el("p","hint","Les progrès s'affichent après les premiers exercices corrigés."));
  const box=$("teacher-items"),open=new Map([...box.querySelectorAll("details")].map(d=>[d.dataset.id,d.open]));
  box.replaceChildren(...r.items.map(teacherItem));if(!r.items.length)box.append(el("p","hint","Aucun exercice."));
  box.querySelectorAll("details").forEach(d=>{if(open.has(d.dataset.id))d.open=open.get(d.dataset.id)});
  if(fill){
    $("teacher-enabled").checked=c.enabled;$("teacher-local").checked=!!c.local_only;$("teacher-subjects").value=c.subjects.join("\n");$("teacher-feedback").textContent="";
    for(const [id,k] of [["every","every_hours"],["session","per_session"],["day","per_day"],["start-hour","start_hour"],["end-hour","end_hour"]])$("teacher-"+id).value=c[k];
    $("teacher-gaps").replaceChildren(...(r.gaps.length?[el("p","hint","Questions que tu as déjà corrigées. Clique pour en faire un sujet :"),...r.gaps.map(g=>{const b=button("+ "+g,()=>{const s=$("teacher-subjects");s.value=(s.value.trim()+"\n"+g).trim();b.remove();$("teacher-feedback").textContent="Pense à enregistrer."},"secondary");return b})]:[]));
  }
  clearTimeout(teacherTimer);
  if(r.running&&$("teacher-dialog").open)teacherTimer=setTimeout(()=>loadTeacher().catch(()=>{}),2000);
}
async function loadTeacher(fill=false){teacherShow(await api("/api/teacher"),fill)}
$("teacher-open").addEventListener("click",async()=>{try{$("teacher-dialog").showModal();await loadTeacher(true)}catch(e){dialogError(e)}});
$("teacher-dialog").addEventListener("close",()=>clearTimeout(teacherTimer));
$("teacher-start").addEventListener("click",async()=>{try{teacherShow(await api("/api/teacher/start",{topic:$("teacher-topic").value}));$("teacher-topic").value=""}catch(e){dialogError(e)}});
$("teacher-stop").addEventListener("click",async()=>{try{teacherShow(await api("/api/teacher/stop",{}));$("teacher-message").textContent="Arrêt en cours…"}catch(e){dialogError(e)}});
$("teacher-clear").addEventListener("click",async()=>{if(!confirm("Effacer le cahier et les progrès affichés ? Les leçons apprises et les questions à trancher restent."))return;try{teacherShow(await api("/api/teacher/clear",{}))}catch(e){dialogError(e)}});
$("teacher-auto").addEventListener("click",async()=>{try{const enabled=$("teacher-auto").dataset.active!=="1";teacherShow(await api("/api/teacher/config",{local_only:true,enabled}),true)}catch(e){dialogError(e)}});
$("teacher-save").addEventListener("click",async()=>{try{
  teacherShow(await api("/api/teacher/config",{enabled:$("teacher-enabled").checked,local_only:$("teacher-local").checked,subjects:$("teacher-subjects").value,every_hours:Number($("teacher-every").value),
    per_session:Number($("teacher-session").value),per_day:Number($("teacher-day").value),start_hour:Number($("teacher-start-hour").value),
    end_hour:Number($("teacher-end-hour").value)}),true);$("teacher-feedback").textContent="Réglages enregistrés."}catch(e){dialogError(e)}});
api("/api/teacher").then(r=>teacherBadge(r.pending.length)).catch(()=>{});

// ----- v0.16.0 : examen -----
const EXAM={en_cours:"En cours",termine:"Terminé",interrompu:"Arrêté",echec:"Échec"};
let examTimer=0;
function scoreBar(topic,good,asked,text){
  const d=el("div","teacher-progress"),bar=el("progress");bar.max=asked;bar.value=good;bar.setAttribute("aria-label",topic);
  d.append(el("span","",topic),el("small","",text),bar);return d;
}
function examRun(r){
  const box=el("details","explorer-trip"),head=el("summary");box.dataset.id=r.id;
  head.append(el("strong","",r.version),el("span","pill"+(r.state==="echec"?" warn":r.state==="termine"?"":" off"),r.state==="termine"?r.good+" sur "+r.asked:EXAM[r.state]||r.state));
  box.append(head,el("small","",new Date(r.created*1000).toLocaleString("fr-FR",{dateStyle:"short",timeStyle:"short"})+(r.skipped?" · "+r.skipped+" question(s) non notée(s)":"")));
  if(r.why)box.append(el("p","",r.why));
  for(const x of r.results){
    const q=el("details","exam-answer"),h=el("summary");h.append(el("span","",x.question),el("span","pill"+(x.ok===null?" off":x.ok?"":" warn"),x.ok===null?"Non noté":x.ok?"Juste":"Faux"));
    q.append(h,teacherAnswer("Réponse de ton IA",x.answer||"(aucune)"),teacherAnswer("Réponse attendue",x.expected));if(x.note)q.append(el("small","",x.note));box.append(q);
  }
  return box;
}
function examShow(r,fill=false){
  const c=r.config;$("exam-state").textContent=r.running?"En cours":c.enabled?"Programmé":"Arrêté";$("exam-state").classList.toggle("off",!r.running&&!c.enabled);
  $("exam-version").textContent=r.version?"Version en service : "+r.version+". Prochain examen : "+r.paper+" questions.":"Aucun modèle local prêt : installe d'abord un modèle.";
  $("exam-start").disabled=r.running||!r.version;$("exam-stop").disabled=!r.running;$("exam-message").textContent=r.message;$("exam-total").textContent=r.total;
  const p=r.progress,box=$("exam-progress");box.replaceChildren();
  if(p&&p.common){
    const g=el("div","metric-grid");for(const [k,v] of [["Avant",p.before+" sur "+p.common],["Après",p.after+" sur "+p.common]]){const m=el("div","metric");m.append(el("span","",k),el("strong","",v));g.append(m)}
    box.append(el("p","hint",p.from+" → "+p.to),g,el("p","",p.after===p.before?"Pas de différence.":(p.after>p.before?"Mieux qu'avant":"Moins bien qu'avant")+(p.clear?", et l'écart est net.":", mais l'écart peut venir du hasard : il faut plus de questions.")));
    if(p.lost.length)box.append(el("p","hint","Réussies avant, ratées maintenant : "+p.lost.join(" · ")));
  }else box.append(el("p","hint","La comparaison s'affiche quand deux versions différentes ont passé l'examen."));
  $("exam-topics").replaceChildren(...Object.entries(r.measures).map(([t,m])=>scoreBar(t,m.good,m.asked,m.good+" sur "+m.asked)));
  $("exam-topic-list").replaceChildren(...[...new Set(r.questions.map(q=>q.topic))].map(t=>new Option(t,t)));
  $("exam-questions").replaceChildren(...r.questions.map(q=>{const row=el("div","note-item"),t=el("div");
    t.append(el("strong","",q.question),el("small","",q.topic+" · "+EXERCISE_KIND[q.kind]+" · "+(q.origin==="toi"?"ajoutée par toi":"mode Professeur")));
    row.append(t,button("Retirer",async()=>{if(!confirm("Retirer cette question de l'examen ? Elle pourra de nouveau être apprise."))return;try{examShow(await api("/api/exam/delete",{id:q.id}))}catch(e){dialogError(e)}},"secondary"));return row}));
  if(!r.questions.length)$("exam-questions").append(el("p","hint","Seulement les 8 questions de base pour l'instant."));
  const runs=$("exam-runs"),key=d=>d.closest("[data-id]").dataset.id+":"+(d.dataset.id?"":[...d.parentNode.children].indexOf(d)),open=new Set([...runs.querySelectorAll("details[open]")].map(key));
  runs.replaceChildren(...r.runs.map(examRun));if(!r.runs.length)runs.append(el("p","hint","Aucun examen."));
  runs.querySelectorAll("details").forEach(d=>{d.open=open.has(key(d))});
  if(fill){$("exam-enabled").checked=c.enabled;$("exam-size").value=c.size;$("exam-start-hour").value=c.start_hour;$("exam-end-hour").value=c.end_hour;$("exam-feedback").textContent=""}
  clearTimeout(examTimer);
  if(r.running&&$("exam-dialog").open)examTimer=setTimeout(()=>loadExam().catch(()=>{}),2000);
}
async function loadExam(fill=false){examShow(await api("/api/exam"),fill)}
$("exam-open").addEventListener("click",async()=>{try{$("exam-dialog").showModal();await loadExam(true);
  const d=await api("/api/direction");$("exam-topic-list").append(...d.direction.objectives.map(o=>new Option(o.text,o.text)))}catch(e){dialogError(e)}});
$("exam-dialog").addEventListener("close",()=>clearTimeout(examTimer));
$("exam-start").addEventListener("click",async()=>{try{examShow(await api("/api/exam/start",{}))}catch(e){dialogError(e)}});
$("exam-stop").addEventListener("click",async()=>{try{examShow(await api("/api/exam/stop",{}));$("exam-message").textContent="Arrêt en cours…"}catch(e){dialogError(e)}});
$("exam-add").addEventListener("click",async()=>{try{examShow(await api("/api/exam/add",{question:$("exam-question").value,answer:$("exam-answer").value,topic:$("exam-topic").value}));$("exam-question").value=$("exam-answer").value=""}catch(e){dialogError(e)}});
$("exam-save").addEventListener("click",async()=>{try{examShow(await api("/api/exam/config",{enabled:$("exam-enabled").checked,size:Number($("exam-size").value),
  start_hour:Number($("exam-start-hour").value),end_hour:Number($("exam-end-hour").value)}),true);$("exam-feedback").textContent="Réglages enregistrés."}catch(e){dialogError(e)}});

// ----- v0.70.0 : tableau de notes -----
const TABLEAU_KIND={atlas:"dans la discussion",locale:"IA seule, sur ce PC","en ligne":"IA en ligne","collée":"réponses collées"},TABLEAU_VERDICT={juste:["Juste",""],faux:["Faux"," warn"],sans:["Ne sait pas"," off"]};
let tableauTimer=0,tableauText="",tableauPick=null,tableauStamp="";
const tableauDate=t=>new Date(t*1000).toLocaleDateString("fr-FR"),tableauTime=s=>s==null?"—":s<60?String(s).replace(".",",")+" s":Math.round(s/60)+" min";
function tableauGap(v){
  if(!v||!v.common)return "—";
  const d=v.after-v.before;return (d>0?"+":d<0?"−":"")+Math.abs(d)+(d?v.clear?", écart net":", peut-être le hasard":"");
}
function tableauTable(head,rows){
  const wrap=el("div","evo-table-wrap"),t=el("table","evo-table"),h=el("tr");h.append(...head.map(x=>el("th","",x)));t.append(h);
  for(const cells of rows){const tr=el("tr");tr.append(...cells.map(c=>{const td=el("td");td.append(c);return td}));t.append(tr)}
  wrap.append(t);return wrap;
}
async function tableauDetail(id){
  const r=await api("/api/tableau/detail",{id}),box=$("tableau-detail");box.replaceChildren();
  const head=el("div","panel-heading");head.append(el("h3","",r.label+" : "+r.good+" sur "+r.total),button("Fermer le détail",()=>box.classList.add("hidden"),"secondary"));box.append(head);
  if(r.models.length&&r.kind==="atlas")box.append(el("p","hint","IA utilisée : "+r.models.join(", ")));
  for(const x of r.answers){
    const q=el("details","exam-answer"),h=el("summary"),[text,cls]=TABLEAU_VERDICT[x.verdict];h.append(el("span","",x.domain+" · "+x.question),el("span","pill"+cls,text));
    q.append(h,teacherAnswer("Réponse lue",x.answer||"(aucune)"),teacherAnswer("Bonne réponse",x.expected));
    if(x.text&&x.text.trim()!==x.answer)q.append(teacherAnswer("Fin de sa réponse complète",x.text));
    box.append(q);
  }
  box.append(button("Supprimer ce résultat",async()=>{if(!confirm("Supprimer ce résultat du tableau ?"))return;try{tableauShow(await api("/api/tableau/delete",{id}));box.classList.add("hidden")}catch(e){dialogError(e)}},"secondary"));
  box.classList.remove("hidden");box.scrollIntoView({block:"nearest"});
}
const tableauOpen=r=>button("Détail",()=>tableauDetail(r.id).catch(dialogError),"secondary");
function tableauShow(r,fill=false){
  const c=r.config;tableauText=r.questionnaire;
  $("tableau-state").textContent=r.running?"En cours":c.enabled?"Programmé":"Arrêté";$("tableau-state").classList.toggle("off",!r.running&&!c.enabled);
  $("tableau-start").disabled=r.running;$("tableau-stop").disabled=!r.running;$("tableau-message").textContent=r.message;
  const stamp=JSON.stringify([r.board,r.history,r.unfinished,r.choices,r.running]);
  if(stamp!==tableauStamp){                       // pendant une série, seul le message change : ne pas effacer ce que la personne lit
    tableauStamp=stamp;
    const name=x=>{const d=el("div","tableau-name");d.append(el("strong","",x.label),el("small","",TABLEAU_KIND[x.kind]+" · "+tableauDate(x.created)));return d};
    $("tableau-board").replaceChildren(r.board.length?tableauTable(["IA","Note","Écart avec Atlas","Erreurs","Temps","",...r.domains],
      r.board.map(x=>[name(x),el("strong","",x.good+" / "+x.total),x.kind==="atlas"?"—":tableauGap(x.versus),x.wrong,tableauTime(x.seconds),tableauOpen(x),...r.domains.map(d=>x.domains[d].good+"/"+x.domains[d].asked)]))
      :el("p","hint","Aucune note pour l'instant. Coche Atlas et une ou deux IA plus bas, puis appuie sur « Commencer »."));
    $("tableau-history").replaceChildren(r.history.length?tableauTable(["Version","Note","Depuis la version d'avant","Erreurs","Temps","IA utilisée",""],
      r.history.map(x=>[name({...x,label:x.version}),el("strong","",x.good+" / "+x.total),tableauGap(x.versus),x.wrong,tableauTime(x.seconds),x.models.join(", ")||"—",tableauOpen(x)]).reverse())
      :el("p","hint","Atlas n'a pas encore passé les questions."));
    if(r.history.length&&!r.history.some(x=>x.version===r.version))$("tableau-history").append(el("p","hint","La version "+r.version+" n'a pas encore été notée."));
    const boxes=$("tableau-choices"),first=tableauPick===null,known=r.choices.map(x=>x.who);
    if(first)tableauPick=new Set([known[0]]);
    boxes.replaceChildren(...r.choices.map(x=>{const l=el("label","memory-toggle"),i=el("input");i.type="checkbox";i.checked=tableauPick.has(x.who);i.addEventListener("change",()=>i.checked?tableauPick.add(x.who):tableauPick.delete(x.who));
      l.append(i,document.createTextNode(" "+x.label+" "),el("small","",TABLEAU_KIND[x.kind]));return l}));
    $("tableau-unfinished").replaceChildren(...(r.running?[]:r.unfinished).map(x=>el("p","hint",x.label+" : "+x.asked+" questions sur "+x.total+". "+x.why+" « Commencer » reprend la suite.")));
  }
  if(fill){$("tableau-enabled").checked=c.enabled;$("tableau-start-hour").value=c.start_hour;$("tableau-end-hour").value=c.end_hour;$("tableau-feedback").textContent=""}
  clearTimeout(tableauTimer);
  if(r.running&&$("tableau-dialog").open)tableauTimer=setTimeout(()=>loadTableau().catch(()=>{}),2000);
}
async function loadTableau(fill=false){tableauShow(await api("/api/tableau"),fill)}
$("tableau-open").addEventListener("click",()=>{$("tableau-dialog").showModal();loadTableau(true).catch(dialogError)});
$("tableau-dialog").addEventListener("close",()=>clearTimeout(tableauTimer));
$("tableau-start").addEventListener("click",async()=>{const online=[...tableauPick].filter(w=>w.startsWith("en-ligne:")).length;
  if(online&&!confirm("Les 40 questions partiront sur Internet vers "+online+" IA en ligne et utiliseront ton quota gratuit. Elles ne contiennent rien de personnel. Continuer ?"))return;
  try{tableauShow(await api("/api/tableau/start",{who:[...tableauPick]}))}catch(e){dialogError(e)}});
$("tableau-stop").addEventListener("click",async()=>{try{tableauShow(await api("/api/tableau/stop",{}));$("tableau-message").textContent="Arrêt en cours…"}catch(e){dialogError(e)}});
$("tableau-copy").addEventListener("click",e=>copyText(tableauText,e.currentTarget));
$("tableau-paste").addEventListener("click",async()=>{try{tableauShow(await api("/api/tableau/paste",{name:$("tableau-name").value,text:$("tableau-text").value}));$("tableau-pasted").textContent="Réponses notées : regarde le classement.";$("tableau-text").value=""}catch(e){dialogError(e)}});
$("tableau-save").addEventListener("click",async()=>{try{tableauShow(await api("/api/tableau/config",{enabled:$("tableau-enabled").checked,start_hour:Number($("tableau-start-hour").value),end_hour:Number($("tableau-end-hour").value)}),true);$("tableau-feedback").textContent="Réglages enregistrés."}catch(e){dialogError(e)}});

// ----- v0.17.0 : labo sécurité -----
const LAB_LEVEL={eleve:["À corriger"," warn"],moyen:["À améliorer"," off"],info:["Info",""]},LAB_KIND={pc:"Ce PC",appareil:"Appareil",site:"Site",code:"Code",fichier:"Fichier",defis:"Défis"};
let labTimer=0,labStamp="";
const labCall=(path,body,done)=>async()=>{try{const r=await api("/api/lab/"+path,body?body():{});labShow(r);if(done)done(r)}catch(e){dialogError(e)}};
function labTarget(t,proof){
  const row=el("div","note-item"),d=el("div");
  d.append(el("strong","",t.name||t.address),el("small","",t.kind==="site"?"Site : "+t.address:t.kind==="appareil"?"Appareil : "+t.address:"L'ordinateur où tourne Atlas"));
  if(t.token){const p=el("p","lab-proof","Preuve : dépose sur ton site un fichier "+proof+" qui contient seulement ce texte : ");p.append(el("code","",t.token));d.append(p)}
  row.append(d,button("Contrôler",labCall("target/check",()=>({id:t.id})),"secondary"));
  if(t.id)row.append(button("Retirer",labCall("target/delete",()=>({id:t.id})),"secondary"));
  return row;
}
function labMarkdown(r){
  const lines=["# Rapport du Labo sécurité","",LAB_KIND[r.kind]+" : "+r.target,new Date(r.created*1000).toLocaleString("fr-FR"),"",...(r.facts||[]).map(([k,v])=>"- "+k+" : "+v),""];
  for(const f of r.findings||[])lines.push("## "+LAB_LEVEL[f.level][0]+" : "+f.title,"",...[f.where,f.detail,f.snippet&&"`"+f.snippet+"`",f.advice&&"Conseil : "+f.advice,f.ai].filter(Boolean).flatMap(x=>[x,""]));
  for(const [t,rows] of r.lists||[])lines.push("## "+t,"","```",...rows,"```","");
  downloadBlob("labo-"+r.id+".md",new Blob([lines.join("\n")],{type:"text/markdown"}));
}
function labReport(r){
  const box=el("details","explorer-trip"),head=el("summary"),all=r.findings||[],bad=all.filter(f=>f.level!=="info").length;box.dataset.id="r"+r.id;
  head.append(el("strong","",r.target),el("span","pill"+(r.state!=="termine"?" off":all.some(f=>f.level==="eleve")?" warn":bad?" off":""),r.state==="termine"?(bad?bad+" à revoir":"Aucune alerte"):{en_cours:"En cours",echec:"Échec",interrompu:"Arrêté"}[r.state]));
  box.append(head,el("small","",LAB_KIND[r.kind]+" · "+new Date(r.created*1000).toLocaleString("fr-FR",{dateStyle:"short",timeStyle:"short"})));
  if(r.why)box.append(el("p","",r.why));
  if(r.facts){const dl=el("dl","lab-facts");for(const [k,v] of r.facts)dl.append(el("dt","",k),el("dd","",v));box.append(dl)}
  all.forEach((f,i)=>{
    const d=el("div","lab-finding"),t=el("div","lab-title");t.append(el("strong","",f.title),el("span","pill"+LAB_LEVEL[f.level][1],LAB_LEVEL[f.level][0]));d.append(t);
    if(f.where)d.append(el("small","",f.where));if(f.detail)d.append(el("p","",f.detail));if(f.snippet)d.append(el("pre","teacher-log",f.snippet));if(f.advice)d.append(el("p","","Conseil : "+f.advice));
    if(f.ai)d.append(teacherAnswer("Ton IA locale",f.ai));else d.append(button("Expliquer",labCall("explain",()=>({id:r.id,index:i})),"secondary"));
    box.append(d);
  });
  if(r.state==="termine"&&!all.length)box.append(el("p","","Aucune alerte. Cela ne prouve pas que tout est sûr."));
  (r.lists||[]).forEach(([t,rows],i)=>{if(!rows.length)return;const d=el("details","exam-answer"),h=el("summary","",t+" ("+rows.length+")");d.dataset.id="r"+r.id+"l"+i;d.append(h,el("pre","teacher-log",rows.join("\n")));box.append(d)});
  if(r.state!=="en_cours"){const row=el("div","button-row");row.append(button("Télécharger",()=>labMarkdown(r),"secondary"),button("Supprimer",labCall("report/delete",()=>({id:r.id})),"secondary"));box.append(row)}
  return box;
}
function labChallenge(c){
  const box=el("details","explorer-trip"),head=el("summary");box.dataset.id="c"+c.id;
  head.append(el("strong","",c.title),el("span","pill"+(c.done===2?"":" off"),c.done===2?"Réussi":c.done?"Solution vue":"Niveau "+c.level));
  box.append(head,el("small","",c.family+(c.ai?" · ton IA : "+(c.ai==="reussi"?"réussi":"raté, leçon apprise"):"")),el("p","",c.story),el("pre","teacher-log",c.material));
  const input=el(c.code?"textarea":"input","lab-input"),out=el("pre","teacher-log hidden"),row=el("div","button-row"),say=el("p");let hint=0;
  input.setAttribute("aria-label","Réponse");input.placeholder=c.code?"Colle ici ton fichier solution.py":c.play?"Ton essai":"Ta réponse";if(c.code){input.rows=5;input.value=c.material}
  if(c.play)row.append(button("Essayer",async()=>{try{const r=await api("/api/lab/play",{id:c.id,text:input.value});out.textContent=r.output;out.classList.remove("hidden")}catch(e){dialogError(e)}},"secondary"));
  row.append(button("Valider",async()=>{say.textContent=c.code?"Test en cours…":"";try{const r=await api("/api/lab/answer",{id:c.id,text:input.value});if(r.good)labShow(r);else say.textContent="Pas encore. Essaie un indice."}catch(e){say.textContent="";dialogError(e)}},"primary"),
    button("Indice",async()=>{try{say.textContent="Indice : "+(await api("/api/lab/hint",{id:c.id,number:hint})).hint;hint=(hint+1)%c.hints}catch(e){dialogError(e)}},"secondary"));
  if(!c.done)row.append(button("Voir la solution",labCall("reveal",()=>({id:c.id})),"secondary"));
  box.append(input,row,out,say);
  if(c.explanation)box.append(teacherAnswer("Ce qui se passe",c.explanation),teacherAnswer("Comment se protéger",c.defense));
  return box;
}
function labShow(r){
  $("lab-busy").classList.toggle("hidden",!r.running);$("lab-message").textContent=r.message;
  for(const id of ["lab-code","lab-file-start","lab-train"])$(id).disabled=r.running;
  $("lab-targets").replaceChildren(...[{id:0,name:"Ce PC",kind:"pc"},...r.targets].map(t=>labTarget(t,r.proof)));
  const reopen=(box,nodes)=>{const open=new Set([...box.querySelectorAll("details[open]")].map(d=>d.dataset.id));box.replaceChildren(...nodes);box.querySelectorAll("details").forEach(d=>{d.open=open.has(d.dataset.id)})};
  reopen($("lab-reports"),r.reports.map(labReport));if(!r.reports.length)$("lab-reports").append(el("p","hint","Aucun rapport."));
  // Les défis ne sont redessinés que s'ils changent : une réponse en cours d'écriture ne doit pas disparaître.
  const stamp=JSON.stringify(r.challenges);if(stamp!==labStamp){labStamp=stamp;reopen($("lab-challenges"),r.challenges.map(labChallenge))}
  $("lab-score").textContent=r.challenges.filter(c=>c.done===2).length+" sur "+r.challenges.length;
  clearTimeout(labTimer);if(r.running&&$("lab-dialog").open)labTimer=setTimeout(()=>loadLab().catch(()=>{}),1500);
}
async function loadLab(){labShow(await api("/api/lab"))}
$("lab-open").addEventListener("click",async()=>{try{$("lab-dialog").showModal();await loadLab()}catch(e){dialogError(e)}});
$("lab-dialog").addEventListener("close",()=>clearTimeout(labTimer));
$("lab-kind").addEventListener("change",()=>{$("lab-address").placeholder=$("lab-kind").value==="site"?"monsite.fr":"192.168.1.20"});
$("lab-add").addEventListener("click",labCall("target/add",()=>({kind:$("lab-kind").value,address:$("lab-address").value,name:$("lab-name").value,mine:$("lab-mine").checked}),()=>{$("lab-address").value=$("lab-name").value="";$("lab-mine").checked=false}));
$("lab-code").addEventListener("click",labCall("code",()=>({folder:$("lab-folder").value})));
$("lab-file-start").addEventListener("click",async()=>{try{const f=$("lab-file").files[0];if(!f)throw Error("Choisis un fichier.");if(f.size>25*1024*1024)throw Error("25 Mo maximum.");labShow(await api("/api/lab/file",{name:f.name,data:await base64File(f)}))}catch(e){dialogError(e)}});
$("lab-train").addEventListener("click",labCall("train"));
$("lab-stop").addEventListener("click",labCall("stop"));

// ----- Lot 4 : évolution autonome -----
async function loadEvolution(fill=false){
  const r=await api("/api/skills/evolution");
  $("evo-state").textContent=r.running?"En cours":"Prêt";$("evo-state").classList.toggle("off",!r.running);
  $("evo-message").textContent=r.message;
  if(fill){$("evo-level").value=r.level;$("evo-hours").value=r.improve_hours;$("evo-studio").checked=r.auto_from_studio}
  const drafts=$("evo-drafts");drafts.replaceChildren();
  if(!r.drafts.length)drafts.append(el("p","hint","Aucun brouillon."));
  for(const d of r.drafts){const row=el("div","note-item");const t=el("div");
    t.append(el("strong","",d.name),el("small","",d.description),el("small","",(d.evaluation?.message||"")+" · origine : "+(d.origin||"?")));
    row.append(t,button("Voir",()=>{$("skill-view-title").textContent=d.name+" (brouillon)";$("skill-view-meta").textContent=d.evaluation?.message||"";$("skill-view-text").textContent=d.body+"\n\nTests :\n"+d.tests.map(x=>"- "+x.question+" => "+x.expect.join(", ")).join("\n");$("skill-view").classList.remove("hidden")}),
      button("Activer",async()=>{try{await api("/api/skills/evolution/accept",{name:d.name});await loadEvolution();await loadSkills()}catch(e){dialogError(e)}}),
      button("Rejeter",async()=>{try{await api("/api/skills/evolution/reject",{name:d.name});await loadEvolution()}catch(e){dialogError(e)}}));
    drafts.append(row)}
  const j=$("evo-journal");j.replaceChildren();
  for(const x of r.journal){const row=el("div","note-item");const t=el("div");
    t.append(el("strong","",new Date(x.time*1000).toLocaleString("fr-FR")+" · "+x.action+(x.name?" · "+x.name:"")),el("small","",(x.by==="atlas"?"par Atlas":"par toi")+(x.detail?" · "+x.detail:"")));
    row.append(t);if(x.version)row.append(button("Revenir à cette version",async()=>{if(!confirm("Restaurer "+x.name+" à la version "+x.version+" ?"))return;try{await api("/api/skills/evolution/restore",{kind:x.kind,name:x.name,version:x.version});await loadEvolution();await loadSkills()}catch(e){dialogError(e)}}));
    j.append(row)}
  if(sk.evoWasRunning&&!r.running)loadSkills().catch(()=>{});sk.evoWasRunning=!!r.running;
}
async function showVersions(it){
  try{const v=await api("/api/skills/versions?kind="+it.kind+"&name="+encodeURIComponent(it.name));
    if(!v.length){dialogError(Error("Aucune version enregistrée pour l'instant."));return}
    const pick=prompt("Versions de "+it.name+" (la plus récente d'abord) :\n"+v.slice(0,15).join("\n")+"\n\nTape la version à restaurer :",v[0]);
    if(pick){await api("/api/skills/evolution/restore",{kind:it.kind,name:it.name,version:pick.trim()});await loadSkills();await loadEvolution()}}catch(e){dialogError(e)}
}
async function showVariants(it){
  try{const rows=await api("/api/skills/variants?name="+encodeURIComponent(it.name)),box=$("skill-variants"),pc=x=>x==null?"pas mesurée":Math.round(x*100)+" %";box.replaceChildren();
    $("skill-variants-title").textContent="Variantes de "+it.name;
    if(!rows.length)box.append(el("p","hint","Aucune variante pour l'instant. Donne des tests à ce skill, puis appuie sur « Améliorer »."));
    for(const v of rows){const row=el("div","note-item"),t=el("div"),d=el("details");
      t.append(el("strong","",new Date(v.at*1000).toLocaleString("fr-FR")+(v.used?" · en service":"")),el("small","","Tests : "+pc(v.score)+" · questions mises de côté : "+pc(v.exam)+" · a servi de départ "+v.children+" fois"+(v.old?" · notée avec d'anciens tests ou une autre IA":"")));
      d.append(el("summary","","Lire la fiche"),el("pre","code-preview",v.description+"\n\n"+v.body));t.append(d);row.append(t);
      if(!v.used)row.append(button("Utiliser",async()=>{if(!confirm("Mettre cette variante en service ? La fiche actuelle reste dans « Versions »."))return;try{await api("/api/skills/evolution/variant",{name:it.name,id:v.id});await loadSkills();await loadEvolution();await showVariants(it)}catch(e){dialogError(e)}},"secondary"));
      box.append(row)}
    $("skill-variants-panel").classList.remove("hidden");$("skill-variants-panel").scrollIntoView({behavior:"smooth"})}catch(e){dialogError(e)}
}
$("skill-variants-close").addEventListener("click",()=>$("skill-variants-panel").classList.add("hidden"));
$("evo-save").addEventListener("click",async()=>{try{await api("/api/skills/evolution/config",{level:$("evo-level").value,improve_hours:Number($("evo-hours").value),auto_from_studio:$("evo-studio").checked});await loadEvolution(true);$("evo-message").textContent="Réglages enregistrés."}catch(e){dialogError(e)}});
$("skills-open").addEventListener("click",()=>{loadEvolution(true).catch(()=>{});clearInterval(sk.evoTimer);sk.evoTimer=setInterval(()=>{if(!$("skills-dialog").open){clearInterval(sk.evoTimer);return}loadEvolution().catch(()=>{})},3000)});

/* ===================== Intelligence évolutive ATLAS (v0.8-exp) ===================== */
(()=>{
const evo={tab:"progres",timer:null,status:null,reportDay:""};
const pct=x=>x==null?"—":(x*100).toFixed(x<0.1&&x>0?1:0)+" %";
const num=x=>x==null?"non mesurable":(typeof x==="number"?x.toLocaleString("fr-FR",{maximumFractionDigits:2}):String(x));
const when=ts=>ts?new Date(ts*1000).toLocaleString("fr-FR"):"—";
function panel(title,extra){const s=el("section","panel");const h=el("div","panel-heading");h.append(el("h3",null,title));if(extra)h.append(extra);s.append(h);return s}
function metrics(items){const g=el("div","metric-grid");for(const [k,v,sub] of items){const m=el("div","metric");m.append(el("span",null,k),el("strong",null,String(v)));if(sub)m.append(el("small",null,sub));g.append(m)}return g}
function table(head,rows){const t=el("table","evo-table");const tr=el("tr");head.forEach(h=>{const th=el("th",null,h);fitCell(th,h);tr.append(th)});t.append(tr);for(const r of rows){const x=el("tr");r.forEach(c=>{const td=el("td");if(c instanceof Node)td.append(c);else{td.textContent=c==null?"—":String(c);fitCell(td,td.textContent)}x.append(td)});t.append(x)}if(!rows.length){const x=el("tr");const td=el("td",null,"Aucune donnée mesurée pour l'instant.");td.colSpan=head.length;x.append(td);t.append(x)}
  // v0.10.1 : enveloppe défilante, le tableau garde sa largeur naturelle au lieu d'écraser ses colonnes.
  const w=el("div","evo-table-wrap");w.append(t);return w}
function card(title,lines){const c=el("div","evo-card");c.append(el("strong",null,title));lines.filter(Boolean).forEach(l=>c.append(el("div",null,l)));return c}
function fiche(e){const res=(()=>{try{return JSON.parse(e.cost)}catch{return{}}})();return card(`${when(e.ts)} · ${e.title}`,[`Hypothèse : ${e.hypothesis}`,`Modification : ${e.change}`,`Verdict : ${e.verdict} · coût : ${res.durée_s??"—"} s`,e.explanation])}

async function loadStatus(){
  const s=await api("/api/evo/status");evo.status=s;
  const sel=$("ev8-mode");if(!sel.options.length){for(const [k,v] of Object.entries(s.modes)){const o=el("option",null,v.split(" :")[0]);o.value=k;sel.append(o)}}
  if(document.activeElement!==sel)sel.value=s.active?s.mode:(s.config.mode||"évolution");
  $("ev8-mode-help").textContent=s.modes[sel.value]||"";
  const g=s.guardian||{};const label=s.active?`${s.modes[s.mode].split(" :")[0]} · Guardian : ${g.state||"?"}`:"Mode classique";
  $("ev8-state").textContent=label;$("ev8-state").classList.toggle("off",!s.active);
  $("ev8-side-state").textContent=label+(g.pause_reasons&&g.pause_reasons.length?" ("+g.pause_reasons.join(", ")+")":"");
  $("ev8-label").textContent=s.active?"Intelligence évolutive active":"Activer l'intelligence évolutive ATLAS";$("ev8-toggle").classList.toggle("on",s.active);
  const q=s.queue;$("ev8-queue").textContent=`File persistante : ${q.queued} en attente, ${q.running} en cours, ${q.done} terminées, ${q.failed} en échec. Processus des moteurs : ${s.worker_alive?"vivant":"arrêté"}.${s.error?" Erreur : "+s.error:""}`;
}

async function renderProgres(){
  const d=await api("/api/evo/progres");const root=$("ev8-tab-progres");
  const info=(box,text,name)=>{const slot=el("div","info-slot"),head=box.firstElementChild;head.append(" ",infoButton(text,name,slot));head.after(slot)},delta=(a,b)=>a==null||b==null?"—":b>a?"+"+((b-a)*100).toFixed(1).replace(".",",")+" points":b<a?"−"+((a-b)*100).toFixed(1).replace(".",",")+" points":"stable";
  const nets=d.réseaux,up=nets.filter(n=>n.après>n.avant).length,neur=nets.reduce((t,n)=>t+(n.neurones||0),0),born=nets.reduce((t,n)=>t+(n.neurones_avant||0),0);
  const out=[];
  if(!d.actif)out.push(card("Ton IA ne se développe pas en ce moment",["Appuie sur « Activer » plus haut, avec le mode « Évolution permanente ». Elle travaille ensuite seule, quand tu n'utilises pas Atlas."]));
  out.push(metrics([["Petits réseaux en service",nets.length],["Neurones",num(neur),born?num(born)+" à leur naissance":""],["Matières en progrès",up+" / "+nets.length],["Exercices inventés par Atlas",d.inventés],["Corrections retenues",d.corrections.total,d.corrections.prêt?"assez pour un entraînement":d.corrections.besoin+" pour un entraînement"],["Versions de l'IA du chat entraînées",d.versions]]));
  const p=panel("Ce qu'elle sait faire de mieux");info(p,INFOS.evoprogres,"ces scores");
  p.append(nets.length?table(["Matière","Score au départ","Score aujourd'hui","Gain","Neurones","Étapes","Entraîné par","Dernier changement"],nets.map(n=>[n.titre,pct(n.avant).replace(".",","),pct(n.après).replace(".",","),delta(n.avant,n.après),n.neurones_avant===n.neurones?num(n.neurones):num(n.neurones_avant)+" puis "+num(n.neurones),n.étapes,n.machine,when(n.changé_le)])):el("p","hint","Rien encore. Les premiers réseaux naissent quelques minutes après l'activation."));
  if(d.à_vide)p.append(el("p","hint",num(d.à_vide)+" tentatives de croissance n'avaient rien donné à cause d'une panne, réparée dans la version 0.63.0."));
  out.push(p);
  const bilan=panel("Bilan d'intelligence vérifiée — ACEE");
  bilan.append(el("p","hint","Examens complets du même niveau et de la même empreinte, sans professeur. Aucune note globale inventée ; un autre niveau est une autre mesure."));
  bilan.append((d.bilan_acee||[]).length?table(["Domaine","Niveau","Premier examen","Dernier examen","Gain","Examens","Dernière mesure"],d.bilan_acee.map(r=>[r.domain,r.level,r.first.correct+"/"+r.first.total,r.latest.correct+"/"+r.latest.total,r.exams>1?delta(r.first.score,r.latest.score):"—",r.exams,when(r.latest.ts)])):el("p","hint","Aucun examen complet enregistré depuis la 0.65."));
  out.push(bilan);
  const cognitive=d.cognitif;
  if(cognitive){
    const p=panel("Mémoire cognitive et conservation des acquis");
    p.append(el("p","hint","Liens entre sujets, sources, compétences et réseaux. Une fiche oriente l'apprentissage ; elle ne prouve ni la maîtrise ni la véracité. Les examens d'un ancien niveau sont revus chaque semaine, sans entraîner sur les réponses de l'examen."));
    p.append(table(["Matière","Sources et corrections","ACEE","Réseaux actifs et score scellé","Régressions"],cognitive.matières.map(r=>[r.titre,r.sources+" sources · "+r.corrections+" corrections · "+(r.projets||0)+" projets"+((r.provenance||[]).length?" (notes "+r.provenance.slice(0,8).map(x=>"#"+x.id).join(", ")+")":""),r.acee.map(a=>a.domain+" : "+a.state+" (niveau "+a.level+")").join(" ; ")||"—",r.dnge.map(n=>n.domain+" : "+(n.score==null?"—":pct(n.score))).join(" ; ")||"—",r.régressions])));
    p.append(table(["Acquis vérifié","Niveau","Dernier résultat","Conservé","Dernier contrôle"],cognitive.révisions.map(r=>[r.domain,r.level,r.correct+"/"+r.total,r.score>=.95?"Oui":"À réviser",when(r.ts)])));
    if(cognitive.benchmark){const b=cognitive.benchmark;p.append(el("p","hint",`Examen natif indépendant : ${b.correct}/${b.total} corrects, ${b.réponses}/${b.total} réponses, niveau ${b.niveau}, ${b.jour}. Ce jeu concerne uniquement les procédures composées.`));}
    if(cognitive.benchmark_langage){const b=cognitive.benchmark_langage;p.append(el("p","hint",`Formulations techniques inédites : ${b.correct}/${b.total} correctes, ${b.réponses}/${b.total} réponses ; ${b.abstentions}/${b.hors_scope} abstentions attendues hors domaine (${b.jour}). Contrôle borné, sans LLM, pas une mesure du langage général.`));}
    if(cognitive.compréhension_native){const b=cognitive.compréhension_native;p.append(el("p","hint",`Interprète appris (intentions et sujets) : ${b.correct}/${b.total} corrects, ${b.réponses}/${b.total} réponses ; ${b.abstentions}/${b.hors_domaine} abstentions hors domaine. ${b.exemples} exemples d'entraînement, ${b.sujets_web} sujets web. ${b.candidat_validé?"Candidat validé":b.repli_initial?"Candidat rejeté, modèle initial conservé":"Candidat rejeté"}. Contrôle limité, pas intelligence générale.`));}
    if(cognitive.déclarations_web?.état==="extraits non vérifiés"){const b=cognitive.déclarations_web;p.append(el("p","hint",`Dernier bilan web : ${b.déclarations} déclarations simples, ${b.règles??0} règles universelles déclarées, ${b.sigles??0} développements de sigles, ${b.oppositions} oppositions lexicales, ${b.pages} pages distinctes. Pas de faits vérifiés.`));}
    if(cognitive.program_language){const b=cognitive.program_language;p.append(el("p","hint",`Compréhension de demandes Python : ${b.correct??0}/${b.total??0} reformulations correctes, ${b.abstentions??0}/${b.hors_domaine??0} abstentions. ${b.actif?"Interprète actif":"Interprète non validé"} ; domaine limité.`));}
    if(cognitive.routeur_appris){const b=cognitive.routeur_appris;p.append(el("p","hint",`Routeur appris : ${b.correct}/${b.total} plans typés corrects, ${b.abstentions}/${b.hors_domaine} rejets attendus ; ${b.actif?"validé":"non validé"}. Test réservé sur cinq compétences, pas compréhension générale.`));}
    if(cognitive.examen_multimoteur){const b=cognitive.examen_multimoteur;p.append(el("p","hint",`Contrôle multimoteur interne : ${b.correct}/${b.total} corrects · ${Object.entries(b.moteurs||{}).map(([k,v])=>k+" "+v.correct+"/"+v.total).join(" · ")}. Ce n’est pas un examen général.`));}
    if(cognitive.raisonnement_causal){const b=cognitive.raisonnement_causal;p.append(el("p","hint",`Inférence causale binaire : ${b.correct}/${b.total} contrôles synthétiques corrects. Les relations restent des hypothèses fournies.`));}
    if(cognitive.coopération_native){const b=cognitive.coopération_native;p.append(el("p","hint",`Chaînes de compétences natives : ${b.correct}/${b.total} contrôles symboliques corrects, ${b.abstentions}/${b.hors_domaine} rejets attendus. Contrôle borné, pas un score neuronal général (${b.jour}).`));}
    if(cognitive.benchmark_projets){const b=cognitive.benchmark_projets;p.append(el("p","hint",`Mini-applications de données : ${b.correct}/${b.total} validées sur ${b.cas} cas synthétiques ; pas de validation de logiciels généraux.`));}
    if(cognitive.benchmark_synthese){const b=cognitive.benchmark_synthese;p.append(el("p","hint",`Synthèse par exemples : ${b.correct}/${b.total} fonctions validées sur des exemples réservés ; grammaire bornée.`));}
    if(cognitive.benchmark_pipeline){const b=cognitive.benchmark_pipeline;p.append(el("p","hint",`Composition Python : ${b.correct}/${b.total} contrôles, ${b.compositions} compositions du registre fermé. ${b.alternatives_total?`${b.alternatives_correct}/${b.alternatives_total} contrôles des variantes de repli.`:""}`));}
    if(cognitive.benchmark_code){const b=cognitive.benchmark_code;p.append(el("p","hint",`Code Python natif : ${b.correct}/${b.total} contrôles réussis, ${Object.keys(b.compétences).length} fonctions du registre. Pas de génération arbitraire.`));}
    if(cognitive.benchmark_circuit){const b=cognitive.benchmark_circuit;p.append(el("p","hint",`Simulation CC idéale : ${b.correct}/${b.total} corrects, ${b.réponses}/${b.total} réponses. Calculs résistifs, pas une validation physique de PCB.`));}
    if(d.routes_chat){const r=d.routes_chat;p.append(el("p","hint",`Voies de réponse (1000 dernières réponses enregistrées au maximum, hors discussions exclues) : ${r.natif} natives, ${r.inconnu_natif} abstentions sans LLM, ${r.llm} via LLM, ${r.non_classe} non classées. Ce n'est pas un taux de bonnes réponses.`));}

    out.push(p);
  }

  const x=panel("Experts neuronaux dans les discussions");
  const configToggle=(title,key,value)=>{const label=el("label","memory-toggle"),cb=el("input");cb.type="checkbox";cb.checked=!!value;label.append(cb,document.createTextNode(" "+title));cb.addEventListener("change",async()=>{cb.disabled=true;try{await api("/api/evo/config",{[key]:cb.checked});await loadStatus();await renderProgres()}catch(e){dialogError(e);cb.checked=!cb.checked}finally{cb.disabled=false}});return label};
  x.append(configToggle("Utiliser les résultats neuronaux vérifiés dans le chat (modèle automatique)","expert_chat",d.config_experts),el("p","hint","Guardian prépare les résultats des petits réseaux qui ont au moins 90 % à leur examen. Une réponse calculée et vérifiée vaut pour cette question précise ; sinon la voie habituelle reste disponible. Pas d'entraînement dans le chat. Les consultations des conversations éphémères et exclues ne sont pas comptées."));
  x.append(table(["Réseau","État du précalcul","Calculs exacts","Consultations","Utilisations"],(d.experts||[]).map(r=>[nets.find(n=>n.id===r.id)?.titre||r.domain,r.state!=="actif"?"Ancienne version":r.ready?"Disponible si option active":r.tested==null?"Pas encore mesuré":"Non disponible",r.tested==null?"—":r.correct+" / "+r.tested,r.consulted,r.used])));
  const plan=panel("Programme d'apprentissage autonome");
  plan.append(configToggle("Prioriser les thèmes de mes corrections approuvées (sans apprendre leurs réponses ici)","curriculum_memory",d.config_mémoire),el("p","hint","Les thèmes détectés dans les discussions autorisées et corrections approuvées orientent le programme. Seuls des exercices calculables et vérifiables sont inventés ; les examens restent séparés."));
  plan.append(configToggle("Apprendre automatiquement les thèmes des pages Web collectées et des fiches de savoir-faire", "curriculum_web", d.config_web),el("p","hint","ACEE travaille les compétences de base, DNGE entraîne les réseaux et ANRE compare les architectures en mode Évolution permanente ou Indépendance stricte. Les pages brutes fonctionnent sans Ollama ni résumé LLM. Les réponses aux exercices viennent de calculs indépendants, pas des pages elles-mêmes."));
  plan.append(table(["Famille","Niveaux créés","Discussions autorisées","Corrections approuvées","Sources et fiches web","Fiches techniques"],(d.programme||[]).map(r=>[r.titre,r.niveaux.join(", ")||"—",r.discussions,r.corrections,r.fiches_web||0,r.fiches.length? r.fiches.join(", "):"—"])));
  const c=panel("Est-ce qu'elle te comprend mieux ?");info(c,INFOS.evocomprehension,"cette mesure");
  c.append(d.compréhension.length?table(["Semaine du","Réponses","À côté, selon toi","Part","Réflexions automatiques","Réponses vérifiées dans le manuel"],d.compréhension.slice(-12).reverse().map(w=>[new Date(w.semaine+"T12:00").toLocaleDateString("fr-FR"),w.réponses,w.à_côté,w.réponses?pct(w.à_côté/w.réponses):"—",w.réflexions,w.manuel])):el("p","hint","La mesure commence à ta prochaine question."));
  const cw=d.compréhension[ d.compréhension.length-1 ];
  if(cw)c.append(el("p","hint",`Rappels contextualisés : ${cw.rappels_contextuels||0} · Relectures de cohérence : ${cw.relectures_coherence||0} · Alertes : ${cw.alertes_coherence||0} · Examen du rappel (règles, pas jugement du modèle) : ${cw.examen_contexte_total?cw.examen_contexte_ok+"/"+cw.examen_contexte_total:"—"}.`));
  out.push(c);
  const l=panel("Ce qu'elle a fait toute seule");
  l.append(d.étapes.length?table(["Date","Étape","Résultat","Détail"],d.étapes.map(e=>[when(e.ts),e.title,e.verdict,e.explanation])):el("p","hint","Rien encore."));
  const m=d.machines;l.append(el("p","hint",m?`Réseau « quelle machine pour quelle tâche » : ${pct(m.réseau)} de bonnes réponses, contre ${pct(m.règle)} pour la règle simple. ${m.utilisé?"Il choisit donc l'ordre des tâches.":"Atlas garde donc la règle simple."}`:`Réseau « quelle machine pour quelle tâche » : ${d.mesures} mesure(s) sur 150, avec au moins deux appareils. Il naîtra tout seul.`));
  out.push(l,x,plan);
  const t=panel("Sa puissance : maintenant et ensuite");info(t,INFOS.evopaliers,"ces paliers");
  t.append(el("p","hint",`Matériel lu sur ce PC : carte de ${num(d.paliers.carte_go)} Go, ${num(d.paliers.ram_go)} Go de mémoire vive.`),table(["Capacité","État","Ce que ça veut dire"],d.paliers.lignes.map(r=>[r.nom,r.actif?"Active":"Pas encore",r.détail])));
  out.push(t,button("Éteindre ou supprimer une création",()=>$("creations-open").click(),"secondary"));root.replaceChildren(...out);
}

async function renderACEE(){
  const d=await api("/api/evo/acee");const root=$("ev8-tab-acee");root.replaceChildren();
  const comps=d.compétences;const valid=comps.filter(c=>c.state==="compétence autonome validée").length;
  const mem=d.mémoires;
  root.append(metrics([["Connaissances (faits actifs)",mem["mémoire sémantique (faits actifs)"]],["Concepts",mem.concepts],["Compétences autonomes validées",`${valid} / ${comps.length}`],["Exercices (24 h)",d["aujourd'hui"].n||0,`${d["aujourd'hui"].ok||0} justes`],["Observations",mem["mémoire épisodique (observations)"]],["Faits contestés",mem["faits contestés"]]]));
  const p1=panel("Degré d'autonomie par domaine");
  p1.append(table(["Domaine","État","Niveau","Confiance","Calibration (Brier, n)"],d.métacognition.domaines.map(x=>[x.domaine,x.état,x.niveau,pct(x.confiance),x.calibration?`${x.calibration.brier} (${x.calibration.n})`:"—"])));
  p1.append(el("p","hint","Brier : écart entre la confiance annoncée et la réussite réelle (0 = parfaitement calibré). Les compétences sont validées sur des jeux de test scellés, sans professeur."));
  root.append(p1);
  const p2=panel("Évaluations sur jeux scellés et usage des professeurs");
  p2.append(table(["Domaine","Niveau","Voie","Professeur","Réussite"],d.évaluations_scellées.map(r=>[r.domain,r.difficulty,r.route,r.teacher?"oui":"non",`${r.ok}/${r.n} (${pct(r.ok/r.n)})`])));
  p2.append(table(["Domaine","Voie (entraînement)","Professeur","Réussite"],d.entraînement.map(r=>[r.domain,r.route,r.teacher?"oui":"non",`${r.ok}/${r.n} (${pct(r.ok/r.n)})`])));
  const llm=d.appels_llm.map(r=>`${r.mode==="strict"?"mode strict":"autres modes"} : ${r.n} ${r.allowed?"connexion(s) vers les professeurs":"tentative(s) bloquée(s)"}`);
  p2.append(el("p","hint",llm.length?"Appels LLM mesurés par la garde technique : "+llm.join(" ; ")+".":"Aucun appel LLM enregistré par la garde technique."));
  root.append(p2);
  const p3=panel("Parler à ACEE (sans LLM)");
  const ta=el("input");ta.placeholder="Ex. : combien font 12 fois 34 ? · les chats sont des mammifères · est-ce que le chat est un animal ?";
  const out=el("div","evo-card");out.append(el("div",null,"ACEE traduit ta phrase dans sa langue interne ACL, raisonne, puis répond. Tu vois chaque étape."));
  const row=el("div","button-row");
  row.append(button("Demander",async()=>{try{const r=await api("/api/evo/ask",{text:ta.value});out.replaceChildren(el("strong",null,r.text),el("div",null,`Compris comme : ${r.kind}${r.acl?" → ACL "+r.acl:""}`),el("div",null,`Voie : ${r.route} · confiance ${pct(r.confidence)} · ${(r.duration*1000).toFixed(1)} ms${r.strategy?" · stratégie "+r.strategy:""}`))}catch(e){dialogError(e)}},"primary"),
          button("Enseigner ce fait / cette règle",async()=>{try{const r=await api("/api/evo/teach",{text:ta.value});out.replaceChildren(el("strong",null,"Appris."),el("div",null,"ACL : "+r.acl),el("div",null,r.contradictions?`${r.contradictions} contradiction(s) détectée(s) : le fait est marqué contesté.`:"Aucune contradiction."))}catch(e){dialogError(e)}},"secondary"));
  p3.append(ta,row,out);root.append(p3);
  const p4=panel("Curiosité : ce qu'ACEE veut apprendre ensuite");
  p4.append(table(["Domaine","Priorité","Lacune","Progrès","Besoin observé","Sources et fiches web","État"],d.curiosité.sujets.map(s=>[s.domaine,s.priorité,s.lacune,s.progrès,s.besoin,s.fiches_web||0,s.état])));
  root.append(p4);
  const p5=panel("Graphe des connaissances");
  p5.append(table(["Sujet","Relation","Objet","Confiance","Statut","Source"],d.graphe.edges.slice(0,80).map(f=>[f.subject.replaceAll("_"," "),f.relation,f.object.replaceAll("_"," "),pct(f.confidence),f.status,f.source])));
  root.append(p5);
  const p6=panel("Mémoires");p6.append(table(["Mémoire","Contenu mesuré"],Object.entries(mem).map(([k,v])=>[k,v])));root.append(p6);
  const cons=el("label","memory-toggle");const cb=el("input");cb.type="checkbox";cb.checked=!!evo.status.config.observe_chat;cons.append(cb,document.createTextNode(" Autoriser ACEE à observer mes conversations (données sensibles masquées)"));
  cb.addEventListener("change",async()=>{try{await api("/api/evo/config",{observe_chat:cb.checked});await loadStatus()}catch(e){dialogError(e)}});
  const p7=panel("Apprentissage quotidien : expériences enregistrées",button("Tout supprimer",async()=>{if(!confirm("Supprimer toutes les expériences enregistrées ?"))return;await api("/api/evo/observations/delete",{all:true});renderACEE()},"secondary"));
  p7.append(cons);
  p7.append(table(["Date","Conversation","Question (filtrée)","Analyse",""],d.observations.map(o=>{let a="—";try{const x=JSON.parse(o.analysis||"{}");a=`${x.kind||"?"}${x.acl?" · "+x.acl:""}${x.comparaison?" · "+x.comparaison+" avec l'assistant":""}`}catch{}return[when(o.ts),o.chat,o.question.slice(0,140)+(o.redacted?` (${o.redacted} masquage·s)`:""),a,button("Supprimer",async()=>{await api("/api/evo/observations/delete",{ids:[o.id]});renderACEE()},"secondary")]})));
  root.append(p7);
}

async function renderDNGE(){
  const d=await api("/api/evo/dnge");const root=$("ev8-tab-dnge");root.replaceChildren();
  const cap=d.capacité||{};
  root.append(metrics([["Réseaux neuronaux",d.réseaux],["Paramètres (toutes versions)",num(d.paramètres_total)],["Experts actifs",d.experts_actifs],["Paramètres actifs",num(d.paramètres_actifs)],["Capacité entraînable estimée",cap.trainable_params?num(cap.trainable_params):"Guardian non démarré",cap.method||""],["Agrandissement possible",d.agrandissement_possible==null?"—":d.agrandissement_possible?"oui":"non"],["PyTorch",d.pytorch_version||"absent",/\+cpu/.test(d.pytorch_version||"")?"version processeur, suffisante pour ces petits réseaux":""]]));
  if(!d.pytorch){const c=card(d.pytorch_erreur?"PyTorch ne démarre pas":"PyTorch absent",["DNGE et ANRE en ont besoin pour créer et faire grandir les réseaux.",d.pytorch_erreur&&"Raison : "+d.pytorch_erreur]);c.append(button("Vérifier & réparer",()=>$("diag-open").click(),"secondary"));root.append(c)}
  const p1=panel("Architectures actuellement chargées (une par compétence neuronale)");
  d.actifs.forEach(n=>p1.append(card(`${n.domain} · ${n.name} v${n.version} · ${num(n.params)} paramètres`,[`Validation ${pct(n.metrics.validation)} · test scellé ${pct(n.metrics.test_scellé)} · entraîné en ${n.metrics.durée_s} s sur ${n.metrics.appareil}`,n.explication])));
  if(!d.actifs.length)p1.append(el("p","hint","Aucun réseau encore : l'usine en créera dès que les moteurs tourneront."));
  root.append(p1);
  const p2=panel("Répartition par appareil");p2.append(table(["Appareil","Rôle","Paramètres actifs"],d.répartition.map(r=>[r.appareil,r.rôle,num(r.paramètres)])));
  p2.append(el("p","hint","Ce PC utilise ces réseaux. Les appareils du mini-datacenter peuvent les entraîner : la colonne « Origine » le dit alors."));root.append(p2);
  const p3=panel("Réseaux en cours d'entraînement");p3.append(table(["Tâche","Détail","Depuis"],d.en_cours.map(t=>[t.kind,t.payload,when(t.updated)])));root.append(p3);
  const p4=panel("Historique des générations et restauration");
  p4.append(table(["#","Tâche","Nom","Version","Paramètres","Validation","Test scellé","Origine","État",""],d.historique.map(n=>[n.id,n.domain,n.name,n.version,num(n.params),pct(n.metrics.validation),pct(n.metrics.test_scellé),n.origin,n.state,n.state!=="actif"?button("Restaurer",async()=>{try{await api("/api/evo/network/restore",{id:n.id});renderDNGE()}catch(e){dialogError(e)}},"secondary"):""])));
  root.append(p4);
  const p5=panel("Fiches d'expérience DNGE");d.expériences.forEach(e=>p5.append(fiche(e)));root.append(p5);
}

function tree(nodes){
  const kids={};const byHash={};nodes.forEach(n=>{byHash[n.hash]=n;(kids[n.parent||"racine"]=kids[n.parent||"racine"]||[]).push(n)});
  const lines=[];const walk=(h,depth)=>{for(const n of (kids[h]||[]).sort((a,b)=>a.génération-b.génération)){lines.push(`${"  ".repeat(depth)}${depth?"└ ":""}${n.hash} g${n.génération} ${n.mutation||""}${n.parent2?" avec "+n.parent2:""} · ${n.statut} · ${n.validation==null?"—":pct(n.validation)}`);if(depth<40)walk(n.hash,depth+1)}};
  walk("racine",0);Object.keys(kids).filter(k=>k!=="racine"&&!byHash[k]).forEach(k=>walk(k,0));
  return lines.join("\n")||"Aucune architecture encore.";
}

async function renderANRE(){
  const d=await api("/api/evo/anre");const root=$("ev8-tab-anre");root.replaceChildren();
  root.append(metrics([["Architectures créées",d.architectures??0],["Rejetées (instables ou invalides)",d.rejetées??0],["Prometteuses (confirmées)",(d.prometteuses||[]).length],["Coût total des expériences",`${Math.round(d.coût_total_s||0)} s`],["Mots inventés (langage ADL)",(d.mots_inventés||[]).length]]));
  const p0=panel("Expériences proposées par ATLAS");
  p0.append(el("p","hint","ATLAS propose lui-même ces tests. Tu acceptes ou refuses ; les catégories préautorisées démarrent seules."));
  p0.append(table(["Proposition","Pourquoi","Coût","Risque","Critère de réussite","État",""],(d.propositions||[]).map(p=>[p.title,p.explanation,p.cost,p.risk,p.criterion,p.state,p.state==="en attente"?(()=>{const r=el("div","button-row");r.append(button("Accepter",async()=>{await api("/api/evo/proposal",{id:p.id,accept:true});renderANRE()},"primary"),button("Refuser",async()=>{await api("/api/evo/proposal",{id:p.id,accept:false});renderANRE()},"secondary"));return r})():""])));
  const auto=el("label","memory-toggle");const cb=el("input");cb.type="checkbox";cb.checked=(evo.status.config.auto_categories||[]).includes("courte");auto.append(cb,document.createTextNode(" Préautoriser les expériences courtes"));
  cb.addEventListener("change",async()=>{const cats=new Set(evo.status.config.auto_categories||[]);cb.checked?cats.add("courte"):cats.delete("courte");await api("/api/evo/config",{auto_categories:[...cats]});await loadStatus()});
  p0.append(auto);root.append(p0);
  const p1=panel("Expérimentations en cours");p1.append(table(["Tâche","Détail","Depuis"],(d.en_cours||[]).map(t=>[t.kind,t.payload,when(t.updated)])));root.append(p1);
  const fam=panel("Familles d'architectures"),by=el("label","memory-toggle"),fb=el("input");fb.type="checkbox";fb.checked=!!d.par_familles;by.append(fb,document.createTextNode(" Chercher par familles, avec croisements (à l'essai)"));
  fb.addEventListener("change",async()=>{try{await api("/api/evo/config",{anre_familles:fb.checked});await renderANRE()}catch(e){fb.checked=!fb.checked;dialogError(e)}});
  fam.append(by,el("p","hint","Les architectures qui se ressemblent forment une famille. Une famille nouvelle est protégée le temps de mûrir, et une famille sans progrès pendant quatre générations laisse sa place. Case décochée, comme au départ : seules les quatre meilleures architectures ont des descendants. Le gain de cette recherche n'est pas encore prouvé."));
  fam.append(table(["Exercice","Famille","Architectures","Meilleure validation","Croisements","État"],(d.familles||[]).slice(0,60).map(f=>[f.tâche,f.nom,f.membres,pct(f.validation),f.croisées,{jeune:"Nouvelle, protégée",active:"Cherche encore",arrêtée:"Ne progresse plus"}[f.état]])));root.append(fam);
  const p2=panel("Arbre généalogique des architectures");const pre=el("div","evo-tree",tree(d.généalogie||[]));p2.append(pre);root.append(p2);
  const p3=panel("Stratégie de recherche apprise");p3.append(table(["Mutation","Succès","Essais"],Object.entries(d.stratégie_de_recherche||{}).map(([k,v])=>[k,v.succès,v.essais])));
  p3.append(el("p","hint","ANRE tire plus souvent les mutations qui ont amélioré leurs parents. Une architecture déjà testée n'est jamais refaite."));root.append(p3);
  const p4=panel("Mots inventés et références");p4.append(table(["Nom","Signification","Score"],(d.mots_inventés||[]).map(o=>[o.name,o.explanation,pct(o.score)])));
  p4.append(table(["Référence","Validation"],(d.références||[]).map(r=>[r.hash,pct(r.fitness.validation)])));root.append(p4);
  const p5=panel("Fiches d'expérience et comparaisons");(d.expériences||[]).forEach(e=>p5.append(fiche(e)));root.append(p5);
}

const LIMIT_LABELS={cpu_percent_max:"Budget CPU des moteurs (% de la machine)",threads_max:"Threads maximum (0 = moitié des cœurs)",ram_gib_max:"RAM maximum des moteurs (Gio, 0 = 25 %)",os_reserve_ram_gib:"Réserve RAM pour Windows (Gio)",disk_reserve_gib:"Réserve disque (Gio)",cpu_temp_pause_c:"Pause si CPU ≥ (°C)",cpu_temp_stop_c:"Arrêt si CPU ≥ (°C)",gpu_temp_pause_c:"Pause si GPU ≥ (°C)",gpu_temp_stop_c:"Arrêt si GPU ≥ (°C)",battery_min_percent:"Batterie minimale (%)",gpu_allowed:"Autoriser le GPU",pause_on_battery:"Pause sur batterie",pause_when_user_active:"Pause pendant que j'utilise ATLAS"};
async function renderGuardian(){
  const g=await api("/api/evo/guardian");const root=$("ev8-tab-guardian");root.replaceChildren();
  const m=g.machine||{};const me=g.measured||{};const eff=g.effective||{};
  root.append(metrics([["État de Guardian",g.state||"—",(g.pause_reasons||[]).join(", ")],["CPU de la machine",m.cpu_percent==null?"non mesurable":m.cpu_percent+" %",`${m.cpu_logical} threads${m.cpu_physical?", "+m.cpu_physical+" cœurs":""}`],["CPU des moteurs (mesuré)",me.engines_cpu_percent==null?"—":me.engines_cpu_percent+" %",eff.cpu_percent_max?`budget ${eff.cpu_percent_max} %`:""],["RAM des moteurs (mesurée)",me.engines_ram_gib==null?"—":num(me.engines_ram_gib)+" Gio",eff.ram_gib_max?`budget ${num(eff.ram_gib_max)} Gio`:""],["RAM disponible",num(m.ram_available_gib)+" Gio",`sur ${num(m.ram_total_gib)} Gio`],["Disque libre",num(m.disk_free_gib)+" Gio"],["Température CPU",m.cpu_temperature_c==null?"non mesurable":num(m.cpu_temperature_c)+" °C",m.cpu_temperature_c==null?"Windows ne la fournit pas sans outil constructeur":""],["Batterie",m.battery?`${m.battery.percent} %`:"aucune",m.battery?(m.battery.plugged?"sur secteur":"sur batterie"):""],["Consommation",(m.gpus||[]).length&&m.gpus[0].power_w!=null?num(m.gpus[0].power_w)+" W (GPU)":"non mesurable"]]));
  const p0=panel("Appareils disponibles");p0.append(table(["Appareil","Détail","Rôle"],[["Ce PC",m.platform||"",`moteurs : ${eff.threads_max||"?"} threads, GPU ${eff.gpu_allowed?"autorisé":"masqué"}`],...(m.gpus||[]).map(x=>[`GPU ${x.index} ${x.name}`,`${num(x.vram_used_gib)}/${num(x.vram_total_gib)} Gio · ${x.temperature_c??"?"} °C · ${x.utilization_pct??"?"} %`,eff.gpu_allowed?"utilisable":"masqué par Guardian"])]));root.append(p0);
  const p1=panel("Limites configurées (appliquées réellement)");const form=el("div","two-fields evo-limits");const lim=g.config_limits||g.limits||{};const inputs={};
  for(const [k,label] of Object.entries(LIMIT_LABELS)){const f=el("label","field");const i=el("input");if(typeof lim[k]==="boolean"){i.type="checkbox";i.checked=lim[k];f.className="memory-toggle";f.append(i,document.createTextNode(" "+label))}else{i.type="number";i.step="any";i.value=lim[k];f.append(document.createTextNode(label),i)}inputs[k]=i;form.append(f)}
  p1.append(form,button("Appliquer les limites",async()=>{const out={};for(const [k,i] of Object.entries(inputs))out[k]=i.type==="checkbox"?i.checked:Number(i.value);try{await api("/api/evo/limits",{limits:out});renderGuardian()}catch(e){dialogError(e)}},"primary"));
  p1.append(el("p","hint","Guardian tourne dans un processus séparé : il ralentit (suspension mesurée), met en pause ou arrête les moteurs. Les moteurs ne peuvent pas modifier ces limites."));root.append(p1);
  const p2=panel("Alertes et journal");p2.append(table(["Date","Niveau","Message"],(g.journal||[]).map(a=>[when(a.ts),a.level,a.message])));root.append(p2);
}

async function renderReport(){
  const root=$("ev8-tab-report");root.replaceChildren();
  const pick=el("input");pick.type="date";pick.value=evo.reportDay||new Date().toISOString().slice(0,10);
  pick.addEventListener("change",()=>{evo.reportDay=pick.value;renderReport()});
  const r=await api("/api/evo/report?day="+encodeURIComponent(pick.value));
  const p=panel("Rapport d'évolution du "+r.jour,pick);p.append(el("p",null,r.résumé));root.append(p);
  const a=panel("Ce qu'ACEE a appris");a.append(table(["Domaine","Voie","Réussite"],r.acee.essais.map(x=>[x.domain,x.route,`${x.ok}/${x.n}`])));
  a.append(table(["Connaissance obtenue","Source"],r.acee.connaissances_obtenues.slice(0,50).map(f=>[`${f.subject} ${f.relation} ${f.object}`,f.source])));
  a.append(table(["Évolution de l'autonomie","Niveau","Note"],r.acee.évolution_autonomie.map(c=>[`${c.domaine} : ${c.état}`,c.niveau,c.note])));root.append(a);
  const b=panel("Réseaux (DNGE) et recherche (ANRE)");b.append(el("p",null,`${r.dnge.réseaux_créés.length} réseau(x) créé(s), ${r.dnge.réseaux_agrandis.length} croissance(s), ${num(r.dnge.paramètres_entraînés)} paramètres entraînés, ${r.anre.architectures_imaginées} architecture(s) imaginée(s) par ANRE.`));root.append(b);
  const c=panel("Améliorations validées / rejetées");c.append(table(["Moteur","Expérience","Verdict"],[...r.améliorations_validées,...r.améliorations_rejetées].map(e=>[e.engine,e.title,e.verdict])));root.append(c);
  const d=panel("Prochains objectifs");d.append(table(["Domaine","Priorité","État"],r.prochains_objectifs.map(s=>[s.domaine,s.priorité,s.état])));root.append(d);
}

const renderers={progres:renderProgres,acee:renderACEE,dnge:renderDNGE,anre:renderANRE,guardian:renderGuardian,report:renderReport};
function showTab(name){evo.tab=name;document.querySelectorAll(".evo-tabs button").forEach(b=>b.className=b.dataset.tab===name?"primary":"secondary");for(const k of Object.keys(renderers))$("ev8-tab-"+k).classList.toggle("hidden",k!==name);refresh(true)}
let busy=false;
async function refresh(force){if(busy&&!force)return;busy=true;try{await loadStatus();if(force||!document.querySelector("#ev8-dialog input:focus, #ev8-dialog select:focus"))await renderers[evo.tab]()}catch(e){showNotice(e.message)}finally{busy=false}}
function open(tab){$("ev8-dialog").showModal();showTab(tab||evo.tab);clearInterval(evo.timer);evo.timer=setInterval(()=>{if(!$("ev8-dialog").open){clearInterval(evo.timer);return}refresh(false)},4000)}
document.querySelectorAll(".evo-nav").forEach(b=>b.addEventListener("click",()=>open(b.dataset.evotab)));
document.querySelectorAll(".evo-tabs button").forEach(b=>b.addEventListener("click",()=>showTab(b.dataset.tab)));
$("ev8-mode").addEventListener("change",()=>{$("ev8-mode-help").textContent=(evo.status&&evo.status.modes[$("ev8-mode").value])||""});
const act=(path,body)=>async()=>{try{await api(path,body?body():{});await refresh(true)}catch(e){dialogError(e)}};
$("ev8-activate").addEventListener("click",act("/api/evo/activate",()=>({mode:$("ev8-mode").value==="classique"?"évolution":$("ev8-mode").value})));
$("ev8-pause").addEventListener("click",act("/api/evo/pause"));
$("ev8-resume").addEventListener("click",act("/api/evo/resume"));
$("ev8-classic").addEventListener("click",act("/api/evo/deactivate"));
$("ev8-rearm").addEventListener("click",act("/api/evo/rearm"));
$("ev8-emergency").addEventListener("click",act("/api/evo/emergency"));
$("ev8-toggle").addEventListener("click",async()=>{try{if(evo.status&&!evo.status.active)await api("/api/evo/activate",{mode:evo.status.config.mode==="classique"?"évolution":evo.status.config.mode});open("acee")}catch(e){dialogError(e)}});
loadStatus().catch(()=>{});setInterval(()=>{if(!$("ev8-dialog").open)loadStatus().catch(()=>{})},15000);
})();

// ----- v0.8.4 : autodiagnostic et réparation -----
(()=>{
  const LABEL={ok:"OK",erreur:"À réparer",attention:"À compléter",info:"Info"};
  let last=null,timer=null;
  function render(r){
    last=r;const checks=r.checks||[];const bad=checks.filter(c=>c.status==="erreur"||c.status==="attention");
    $("diag-count").textContent=bad.length;
    const job=r.job||{};
    const errs=checks.filter(c=>c.status==="erreur").length;
    // v0.22.0 : sans IA locale (Ollama absent, arrêté ou sans modèle), Atlas s'ouvre quand même et propose tout en un clic.
    const noAi=!!r.no_ai&&!job.active;
    $("diag-banner").classList.toggle("hidden",!(errs||job.active||noAi));
    $("diag-banner-text").textContent=job.active?(job.id==="tout"?"Installation en cours : ":"Réparation automatique en cours : ")+(job.text||"")
      :noAi?"Atlas n'a pas encore d'IA sur ce PC. Un clic installe Ollama, le démarre et télécharge l'IA conseillée, puis celle qui voit les images (tailles affichées avant). En attendant, les IA en ligne restent utilisables."
      :errs+" composant(s) d'Atlas à réparer.";
    $("diag-banner-install").classList.toggle("hidden",!noAi);
    $("diag-state").textContent=job.active?"Réparation…":checks.length?(bad.length?bad.length+" à traiter":"Tout est prêt"):"Vérification…";
    $("diag-state").classList.toggle("off",!!bad.length);
    const list=$("diag-list");list.replaceChildren();
    for(const c of checks){
      const row=el("div","diag-row "+c.status);const t=el("div");t.append(el("strong","",c.label+" · "+(LABEL[c.status]||c.status)),el("small","",c.detail||""));row.append(t);
      if(c.fiche){const i=button("En savoir plus",()=>window.openManualSheet&&window.openManualSheet(c.fiche),"link-inline");t.append(i)}
      if(c.repair){const b=button(c.status==="info"||["model","vision"].includes(c.repair)?"Installer":"Réparer",()=>fix([c.repair]),"secondary");b.disabled=!!job.active;row.append(b)}
      list.append(row);
    }
    $("engine-repair").disabled=!!job.active;
    $("diag-fix-all").disabled=!!job.active||!checks.some(c=>c.repair&&!HEAVY.includes(c.repair)&&c.status!=="info");
    $("diag-log").textContent=(job.log||[]).join("\n")||"Aucune réparation.";
  }
  // v0.27.0 : le moteur des IA, contrôle par contrôle. L'essai d'Internet peut prendre quelques secondes.
  async function engineReport(){
    $("engine-state").textContent="Vérification…";$("engine-state").classList.remove("off");
    try{
      const r=await api("/api/engine/report");
      $("engine-state").textContent=r.ok?"Il marche":"À réparer";$("engine-state").classList.toggle("off",!r.ok);
      $("engine-report").replaceChildren(...r.rows.map(x=>{const row=el("div","diag-row "+x.status),t=el("div");t.append(el("strong","",x.label+" · "+(LABEL[x.status]||x.status)),el("small","",x.detail));row.append(t);return row}));
    }catch(e){$("engine-state").textContent="Illisible";$("engine-report").replaceChildren(el("p","hint",e.message))}
  }
  async function load(){const was=last&&last.job&&last.job.active;try{render(await api("/api/diagnostic"))}catch(e){return}if(was&&!last.job.active&&$("diag-dialog").open)engineReport()}
  // Trop gros, ou seulement utiles à certains : installés un par un, ou par « Tout installer ».
  const HEAVY=["model","vision","docker","kicad","tailscale"];
  async function fix(ids){
    if(ids.includes("model")&&!confirm("Télécharger le modèle Atlas recommandé ? Plusieurs gigaoctets."))return;
    if(ids.includes("vision")&&!confirm("Télécharger l'IA de vision ("+((last&&last.checks||[]).find(c=>c.id==="vision")||{}).size+") ? Elle regarde tes images sur ce PC."))return;
    if(ids.includes("docker")&&!confirm("Installer Docker Desktop (environ 600 Mo) ? Windows demandera l'autorisation administrateur."))return;
    if(ids.includes("kicad")&&!confirm("Installer KiCad ? 1 Go à télécharger, 10 Go sur le disque. Windows demandera ton autorisation."))return;
    try{render(await api("/api/diagnostic/repair",{ids}))}catch(e){dialogError(e)}
  }
  function open(){$("diag-dialog").showModal();engineReport();api("/api/diagnostic/run",{}).then(render).catch(()=>{})}
  $("diag-open").addEventListener("click",open);$("diag-banner-open").addEventListener("click",open);
  $("diag-banner-install").addEventListener("click",()=>window.openInstallAll&&window.openInstallAll());
  $("engine-repair").addEventListener("click",()=>fix(["ollama"]));
  $("diag-refresh").addEventListener("click",()=>{engineReport();api("/api/diagnostic/run",{}).then(render).catch(dialogError)});
  $("diag-fix-all").addEventListener("click",()=>fix((last&&last.checks||[]).filter(c=>c.repair&&!HEAVY.includes(c.repair)&&c.status!=="info").map(c=>c.repair)));
  load();timer=setInterval(()=>{if($("diag-dialog").open||(last&&last.job&&last.job.active)||!last||!(last.checks||[]).length)load()},4000);
})();

// ----- v0.20.0 : « Tout installer » : un seul accord, toutes les étapes à la suite -----
(()=>{
  const STATE={"à faire":"○","en cours":"…","faite":"✓","échec":"✗","ignorée":"–","plus tard":"⏸"};
  let plan=null,timer=0;
  function draw(){
    const box=$("install-steps");box.replaceChildren();
    const job=plan.job||{},busy=!!job.active;
    for(const r of plan.steps){
      const lab=el("label","install-step"+(r.needed?"":" done")),c=el("input");c.type="checkbox";c.value=r.id;
      c.checked=r.needed&&(r.default||r.checkedByUser);c.disabled=!r.needed||busy;
      c.addEventListener("change",()=>{r.checkedByUser=c.checked;r.default=c.checked;total()});
      const t=el("span");t.append(el("strong","",r.label+(r.needed?"":r.impossible?" · impossible ici":" · déjà prêt")),el("small","",r.impossible||r.size+(r.note&&r.needed?" · "+r.note:"")));
      lab.append(c,t);
      if(r.fiche){const i=button("i",e=>{e.preventDefault();window.openManualSheet&&window.openManualSheet(r.fiche)},"info");i.type="button";i.title="Ce logiciel expliqué : à quoi il sert, sa taille, ce qui manque sans lui";i.setAttribute("aria-label","Explication : "+r.label);lab.append(i)}
      if(r.blocked)lab.classList.add("blocked");box.append(lab);
    }
    total();progress(job);
  }
  function chosen(){return plan?plan.steps.filter(r=>r.needed&&r.default).map(r=>r.id):[]}
  function total(){
    const ids=chosen(),busy=!!(plan.job&&plan.job.active);$("install-blocked").classList.toggle("hidden",!plan.steps.some(r=>r.blocked&&r.needed));
    $("install-total").textContent=busy?"Installation en cours":ids.length?ids.length+" étape"+(ids.length>1?"s":""):"Tout est prêt";
    $("install-go").disabled=busy||!ids.length;$("install-admin").classList.toggle("hidden",!plan.steps.some(r=>r.admin&&ids.includes(r.id)));
  }
  function progress(job){
    const steps=job&&job.id==="tout"?job.steps||{}:null;$("install-progress").classList.toggle("hidden",!steps);if(!steps)return;
    const names=Object.fromEntries(plan.steps.map(r=>[r.id,r.label]));
    $("install-state").replaceChildren(...Object.entries(steps).map(([id,st])=>{const li=el("li",st.replace(" ","-"),(STATE[st]||"")+" "+(names[id]||id)+" : "+st);li.dataset.state=st;return li}));
    $("install-log").textContent=(job.log||[]).join("\n");$("install-reboot").classList.toggle("hidden",!job.reboot||!!job.active);
    if(!job.active&&job.ok!==null)$("install-total").textContent=job.ok?"Terminé":"Terminé avec des erreurs";
  }
  async function poll(){
    clearTimeout(timer);
    try{const r=await api("/api/diagnostic");plan.job=r.job;total();progress(r.job);
      if(r.job&&r.job.active&&$("install-dialog").open)timer=setTimeout(poll,2000);
      else if(r.job&&r.job.id==="tout"){refreshStatus();plan=await api("/api/diagnostic/plan");draw()}
    }catch(e){}
  }
  async function openDialog(){
    $("install-steps").replaceChildren(el("p","hint","Atlas vérifie ce qui manque sur ce PC…"));$("install-total").textContent="Vérification…";$("install-go").disabled=true;
    $("install-dialog").showModal();
    try{plan=await api("/api/diagnostic/plan");draw();if(plan.job&&plan.job.active)poll()}catch(e){$("install-steps").replaceChildren(el("p","notice",e.message))}
  }
  window.openInstallAll=openDialog;
  const sheet=id=>()=>window.openManualSheet&&window.openManualSheet(id);
  $("install-software").addEventListener("click",sheet("logiciels-atlas"));$("install-bios").addEventListener("click",sheet("virtualisation"));$("install-reboot-why").addEventListener("click",sheet("redemarrage-installation"));
  $("install-reboot-now").addEventListener("click",async()=>{
    if(!confirm("Windows redémarre dans une minute. Enregistre ton travail ouvert. Continuer ?"))return;
    try{await api("/api/diagnostic/reboot",{confirm:true});$("install-reboot-now").disabled=true;$("install-reboot-cancel").classList.remove("hidden");showNotice("Redémarrage dans une minute. Atlas se rouvrira tout seul et finira l'installation.")}catch(e){dialogError(e)}
  });
  $("install-reboot-cancel").addEventListener("click",async()=>{try{await api("/api/diagnostic/reboot",{confirm:true,cancel:true});$("install-reboot-now").disabled=false;$("install-reboot-cancel").classList.add("hidden");showNotice("Redémarrage annulé. Redémarre quand tu veux : Atlas finira l'installation ensuite.")}catch(e){dialogError(e)}});
  $("diag-install-all").addEventListener("click",openDialog);
  $("install-go").addEventListener("click",async()=>{
    const ids=chosen();if(!ids.length)return;$("install-go").disabled=true;
    try{const r=await api("/api/diagnostic/install-all",{ids,confirm:true});plan.job=r.job;draw();poll()}catch(e){dialogError(e);total()}
  });
})();

// ----- v0.23.0 : reprendre les données exportées à la désinstallation -----
(()=>{
  const say=(t,bad)=>{const n=$("restore-message");n.textContent=t;n.classList.toggle("hidden",!t);n.classList.toggle("warning",!!bad)};
  async function load(){
    try{
      const r=await api("/api/mesdonnees"),box=$("restore-list");box.replaceChildren();
      for(const x of r.exports){
        const row=el("div","diag-row"),t=el("div");t.append(el("strong","","Export du "+new Date(x.date*1000).toLocaleString("fr-FR",{dateStyle:"long",timeStyle:"short"})),el("small","",(x.done?"Déjà repris · ":"")+x.types.join(", ")));
        const b=button("Choisir",()=>{$("restore-folder").value=x.folder;$("restore-go").focus()},"secondary");b.disabled=x.done;b.title=x.folder;row.append(t,b);box.append(row);
      }
      if(r.result)return r.result;
    }catch(e){say(e.message,true)}
  }
  window.openRestore=()=>{if(!$("diag-dialog").open)$("diag-open").click();$("restore-panel").scrollIntoView({block:"start"});$("restore-folder").focus()};
  $("diag-open").addEventListener("click",load);
  $("restore-go").addEventListener("click",async()=>{
    const folder=$("restore-folder").value.trim();if(!folder){say("Écris ou choisis le dossier exporté.",true);return}
    if(!confirm("Reprendre les données de ce dossier ? Elles s'ajoutent à celles d'ici. Rien n'est effacé."))return;
    $("restore-go").disabled=true;say("Vérification de l'export…");
    try{const r=await api("/api/mesdonnees/reprendre",{folder,confirm:true});say("Export vérifié : "+r.types.join(", ")+". Ferme Atlas, puis rouvre-le : la reprise se fait au démarrage.")}
    catch(e){say(e.message,true)}finally{$("restore-go").disabled=false}
  });
  load().then(r=>{if(r)showNotice(r.ok?"Tes données sont de retour : "+r.types.join(", ")+".":"Reprise des données impossible : "+r.error+" Rien n'a été effacé dans l'export.")});
})();

// ----- v0.8.5 : fichiers joints et espace de travail -----
state.attachments=[];
const MAX_FILES=10;
function fileExt(name){const m=/\.([a-z0-9_]{1,9})$/i.exec(name||"");return m?m[1].toUpperCase():"?"}
function fileSize(n){return n>=1048576?(n/1048576).toFixed(1).replace(".",",")+" Mo":Math.max(1,Math.round((n||0)/1024))+" Ko"}
function fileDetails(f){if(f.kind==="Dossier")return ["Dossier",f.count+(f.count>1?" fichiers":" fichier"),fileSize(f.size)].join(" · ");return [f.kind||fileExt(f.name),f.size?fileSize(f.size):"",f.chars&&f.kind!=="Image"?(f.chars<1000?f.chars+" car.":Math.round(f.chars/1000)+" k car."):""].filter(Boolean).join(" · ")}
const thumbs=new Map();
function thumbOf(f){
  // Demandée avec le jeton de la fenêtre, comme le reste : une simple adresse d'image serait refusée. Gardée tant qu'Atlas est ouvert.
  const key=f.id||f.name+"\n"+f.content;
  if(!thumbs.has(key)){
    if(thumbs.size>=100)thumbs.delete(thumbs.keys().next().value);
    const job=api("/api/files/preview",f.id?{id:f.id}:{name:f.name,content:f.content});thumbs.set(key,job);
    job.then(r=>{if(r.page)thumbs.delete(key)},()=>thumbs.delete(key));      // une page HTML ne sert qu'une fois
  }
  return thumbs.get(key);
}
// Une longue conversation ne prépare que les miniatures qu'on va voir.
const sight=new IntersectionObserver(list=>{for(const e of list)if(e.isIntersecting){sight.unobserve(e.target);e.target.show()}},{rootMargin:"400px"});
function pageFrame(url){
  // Page HTML en réduction : sans script, sans Internet, et inerte.
  const box=el("span","thumb-frame"),frame=el("iframe");frame.setAttribute("sandbox","");frame.tabIndex=-1;frame.title="Miniature de la page";frame.src=url;box.append(frame);
  new ResizeObserver(()=>{const k=box.clientWidth/1100;if(k){frame.style.transform="scale("+k+")";frame.style.height=box.clientHeight/k+"px"}}).observe(box);
  return box;
}
function filePicture(f){
  // Miniature : image du contenu, sinon début du texte en petite page, sinon type du fichier (v0.24.0, tous les formats depuis v0.38.0).
  const page=()=>{
    const text=String(f.excerpt||"").trim();
    if(!text)return el("span","thumb-type",f.loading?"":f.kind==="Dossier"?"Dossier":fileExt(f.name));
    if(/^(CSV|TSV|Excel)$/.test(f.kind)){
      const lines=text.split("\n").filter(l=>l.trim()&&!l.startsWith("## ")).slice(0,9);
      const sep=f.kind==="TSV"?"\t":f.kind==="Excel"||(lines[0]||"").includes(";")?";":(lines[0]||"").includes("\t")?"\t":",";
      const table=el("table","thumb-page thumb-table");
      for(const l of lines){const tr=el("tr");for(const c of l.split(sep).slice(0,5))tr.append(el("td","",c.replace(/^"|"$/g,"")));table.append(tr)}
      return table;
    }
    return el("span","thumb-page",text);
  };
  const picture=src=>{
    const drawing=src.startsWith("data:image/svg"),img=el("img","thumb-image"+(drawing?" thumb-drawing":f.kind==="Image"||f.local?"":" thumb-doc"));img.alt="";img.draggable=false;
    img.addEventListener("error",()=>img.replaceWith(page()),{once:true});img.src=src;return img;
  };
  if(f.local)return picture(f.local);
  if(!f.id&&f.content==null)return page();
  const wait=el("span","thumb-wait");
  wait.show=()=>thumbOf(f).then(r=>wait.replaceWith(r.image?picture(r.image):r.page?pageFrame(r.page):page()),()=>wait.replaceWith(page()));
  sight.observe(wait);return wait;
}
function shownPart(name,kind){
  if(kind==="Dossier")return " · contenu du dossier";
  const e=fileExt(name).toLowerCase();
  return /^(pdf|docx?|docm|dotx|odt|rtf|epub)$/.test(e)?" · première page":/^(xlsx?|xlsm|ods)$/.test(e)?" · première feuille":/^(pptx?|odp)$/.test(e)?" · première diapositive":/^(zip|rar|7z|tar|t?gz|t?bz2|t?xz)$/.test(e)?" · contenu de l'archive":/^(html?)$/.test(e)?" · page sans ses scripts":"";
}
function fileTile(f,remove){
  const tile=el("div","file-tile"+(f.loading?" loading":""));
  const open=button("",()=>openPreview(f),"file-open");open.title=f.loading?"Lecture en cours…":"Agrandir l'aperçu de "+f.name;open.disabled=!!f.loading;
  const pic=el("span","file-picture");pic.append(filePicture(f));
  if(f.kind!=="Image"&&!f.local)pic.append(el("span","file-badge",f.kind==="Dossier"?"DOSSIER":fileExt(f.name)));
  open.append(pic,el("span","file-name",f.name),el("small","",f.loading?f.progress||"Lecture…":fileDetails(f)));tile.append(open);
  if(remove){const x=button("×",remove,"file-remove");x.title="Retirer";x.setAttribute("aria-label","Retirer "+f.name);tile.append(x)}
  return tile;
}
function openPreview(f){
  $("preview-title").textContent=f.name;$("preview-sub").textContent=fileDetails(f)+shownPart(f.name,f.kind);
  $("preview-body").replaceChildren(filePicture(f));$("preview-dialog").showModal();
}
$("preview-dialog").addEventListener("click",e=>{if(e.target===$("preview-dialog"))$("preview-dialog").close()});
function renderAttachments(){
  $("attach-list").replaceChildren(...state.attachments.map(f=>fileTile(f,()=>{state.attachments=state.attachments.filter(a=>a!==f);renderAttachments()})));
}
async function attachFiles(files){
  // Trombone, glisser-déposer et coller passent tous par ici.
  const failures=[],queue=[];
  for(const f of files){
    if(state.attachments.length>=MAX_FILES){failures.push(f.name+" : 10 fichiers maximum par message. Pour en envoyer plus, joins leur dossier");continue}
    const big=tooBig(f.size,"fichier");if(big){failures.push(f.name+" : "+big);continue}
    const item={name:f.name,size:f.size,loading:true};state.attachments.push(item);queue.push([f,item]);
  }
  renderAttachments();showNotice(failures.join(" | "));
  for(const [f,item] of queue){
    if(!state.attachments.includes(item))continue;   // retiré avant d'être lu
    try{
      // L'image s'affiche tout de suite, sans attendre la lecture de son texte.
      if(/^image\/(png|jpeg|gif|webp|bmp)$/.test(f.type)&&f.size<=PARCEL){item.local="data:"+f.type+";base64,"+await base64File(f);renderAttachments()}
      const saved=await sendWhole("/api/files/upload",{name:f.name},f,"fichier",t=>{item.progress=t;renderAttachments()});
      if(saved.note)failures.push(saved.note);
      if(saved.thumb)delete item.local;
      Object.assign(item,saved,{loading:false});
    }catch(e){const why=e.message||"lecture impossible";failures.push(why.startsWith(f.name)?why:f.name+" : "+why);state.attachments=state.attachments.filter(a=>a!==item)}
    renderAttachments();
  }
  if(failures.length)showNotice(failures.join(" | "));
}
$("attach-files").addEventListener("change",()=>{const input=$("attach-files");const files=[...input.files];input.value="";attachFiles(files)});

// ----- v0.24.0 : glisser-déposer et coller des fichiers -----
(()=>{
  let timer=null;
  const hide=()=>{clearTimeout(timer);$("drop-zone").classList.add("hidden")};
  const hasFiles=e=>[...(e.dataTransfer?.types||[])].includes("Files");
  // Un champ « Choisir un fichier » reçoit lui-même ce qu'on dépose dessus.
  const ownField=e=>e.target instanceof Element&&e.target.closest('input[type="file"]');
  const inDialog=()=>document.querySelector("dialog[open]");
  document.addEventListener("dragover",e=>{
    if(!hasFiles(e)||ownField(e))return;
    e.preventDefault();       // sans cela, la fenêtre quitterait Atlas pour ouvrir le fichier
    if(inDialog()){e.dataTransfer.dropEffect="none";return}
    e.dataTransfer.dropEffect="copy";$("drop-zone").classList.remove("hidden");clearTimeout(timer);timer=setTimeout(hide,900);
  });
  document.addEventListener("dragleave",e=>{if(!e.relatedTarget)hide()});
  document.addEventListener("drop",e=>{
    hide();if(!hasFiles(e)||ownField(e))return;
    e.preventDefault();if(inDialog())return;
    const files=[],folders=[];
    for(const i of e.dataTransfer.items){if(i.kind!=="file")continue;const entry=i.webkitGetAsEntry?.();if(entry?.isDirectory){folders.push(entry);continue}const f=i.getAsFile();if(f)files.push(f)}
    $("prompt").focus();
    const reading=attachFiles(files);
    if(folders.length)reading.then(()=>attachEntries(folders));
  });
  document.addEventListener("paste",e=>{
    const data=e.clipboardData;if(!data?.files.length||inDialog())return;
    if([...data.types].includes("text/plain"))return;     // Word et Excel copient aussi une image : le texte passe d'abord
    e.preventDefault();const time=new Date().toLocaleTimeString("fr-FR").replace(/:/g,"-");
    attachFiles([...data.files].map(f=>f.name==="image.png"?new File([f],"capture "+time+".png",{type:f.type}):f));
  });
})();
async function loadWorkspace(){
  const pid=currentProject();const r=await api("/api/files"+(pid?"?project="+pid:""));$("workspace-path").textContent="Dossier : "+r.workspace;
  const list=$("workspace-list");list.replaceChildren();
  if(!r.files.length)list.append(el("p","hint","Aucun fichier pour le moment. Demande à Atlas de créer un document, puis « Enregistrer dans Mes fichiers »."));
  workspacePick(r.files);
  for(const f of r.files){const row=el("div","diag-row ok");const pick=el("input");pick.type="checkbox";pick.value=f.name;pick.title="Choisir ce fichier pour en télécharger plusieurs";pick.setAttribute("aria-label","Choisir "+f.name);const t=el("div");t.append(el("strong","",f.name),el("small","",Math.ceil(f.size/1024)+" Ko · "+new Date(f.modified*1000).toLocaleString("fr-FR")));
    const get=button("Télécharger",()=>downloadFiles([f.name],f.size),"secondary");get.title="Enregistrer une copie, telle quelle ou compressée, dans le dossier de ton choix";
    row.append(pick,t,get,button("Joindre",async()=>{try{state.attachments.push(await sendFile("/api/files/open",{name:f.name,project:currentProject()}));renderAttachments();$("workspace-dialog").close();$("prompt").focus()}catch(e){dialogError(e)}},"secondary"));list.append(row)}
}
$("workspace-open").addEventListener("click",()=>{$("workspace-dialog").showModal();loadWorkspace().catch(dialogError)});

// ----- v0.8.8 : projets façon Claude -----
state.projects=[];const proj={id:null,data:null};
async function loadProjects(){state.projects=await api("/api/projects");renderProjects();renderChats()}
function renderProjects(){
  const list=$("project-list");list.replaceChildren();
  if(!state.projects.length){list.append(el("p","hint side-hint","Aucun projet : clique sur l'icône dossier ＋ pour en créer un."));}
  for(const p of state.projects){
    const b=button("",()=>openProject(p.id).catch(dialogError),"project-entry"+(currentProject()===p.id?" active":""));
    const t=el("span","",p.name);t.prepend(icon(p.pinned?"pin":"folder"));b.append(t,el("small","",String(p.chat_count)));b.title=p.description||p.name;list.append(b);
  }
}
function renderProjectPicker(cur){
  const sel=$("chat-project");const val=cur&&cur.project?String(cur.project):"";
  state.projects=state.projects||[];sel.replaceChildren(new Option("Aucun projet",""),...state.projects.map(p=>new Option(p.name,String(p.id))));
  sel.value=val;sel.disabled=state.busy||!(state.chat>0);
  const p=state.projects.find(x=>String(x.id)===val);
  $("subtitle").textContent=state.chat<0?"Rien n'est écrit sur le disque ni appris. Elle disparaît à la fermeture d'Atlas.":p?"Projet : "+p.name+(p.description?" — "+p.description:""):"Ton assistant personnel, sur ton ordinateur.";
  document.querySelectorAll(".project-entry").forEach((b,i)=>b.classList.toggle("active",state.projects[i]&&String(state.projects[i].id)===val));
}
$("chat-project").addEventListener("change",async()=>{if(!state.chat)return;try{await api("/api/projects/chat/move",{chat:state.chat,project:$("chat-project").value||null});await loadChats();await loadProjects();if(currentProject())applyProjectSettings(currentProject())}catch(e){popError(e)}});
function applyProjectSettings(pid){
  const p=state.projects.find(x=>x.id===pid);if(!p)return;const s=p.settings||{};
  if(s.persona)$("persona").value=s.persona;
  if(s.web_mode){$("web-mode").value=s.web_mode;if(typeof updatePrivacy==="function")updatePrivacy()}
  if(s.model&&[...$("model").options].some(o=>o.value===s.model))$("model").value=s.model;
  if(s.agent&&[...$("chat-agent").options].some(o=>o.value===s.agent))$("chat-agent").value=s.agent;
  optionsNow();
}
function fillSelect(id,source){const sel=$(id);const keep=sel.options[0];sel.replaceChildren(keep,...[...$(source).options].filter(o=>o.value&&o.value!=="auto"&&o.value!=="none"&&!isOnline(o.value)).map(o=>new Option(o.textContent,o.value)))}
async function openProject(id){
  fillSelect("project-model","model");fillSelect("project-agent","chat-agent");
  proj.id=id;proj.data=id?await api("/api/project?id="+id):null;const p=proj.data;
  $("project-heading").textContent=p?p.name:"Nouveau projet";
  $("project-sub").textContent=p?(p.chats.length+" conversation(s) · "+p.files.length+" fichier(s) de connaissances"):"Crée un espace avec ses propres conversations, instructions et fichiers.";
  $("project-name").value=p?p.name:"";$("project-description").value=p?p.description:"";$("project-instructions").value=p?p.instructions:"";
  const s=p?p.settings:{};$("project-model").value=s.model||"";$("project-persona").value=s.persona||"";$("project-web").value=s.web_mode||"";$("project-agent").value=s.agent||"";
  $("project-memory").value=p?p.memory:"";$("project-folder").textContent=p?"Dossier des fichiers du projet : "+p.folder:"";
  $("project-save").textContent=p?"Enregistrer":"Créer le projet";
  $("project-pin").textContent=p&&p.pinned?"Désépingler":"📌 Épingler";$("project-archive").textContent=p&&p.archived?"Désarchiver":"Archiver";
  document.querySelectorAll(".project-existing").forEach(x=>x.classList.toggle("hidden",!p));
  for(const id of ["project-pin","project-archive","project-export","project-delete"])$(id).classList.toggle("hidden",!p);
  const chats=$("project-chats");chats.replaceChildren();
  if(p&&!p.chats.length)chats.append(el("p","hint","Aucune conversation : commence-en une, ou choisis ce projet dans le menu « Projet » d'une conversation."));
  for(const c of p?p.chats:[]){const row=el("div","diag-row ok");const t=el("div");t.append(el("strong","",c.title),el("small","",new Date(c.updated*1000).toLocaleString("fr-FR")));
    row.append(t,button("Ouvrir",async()=>{$("project-dialog").close();await selectChat(c.id)},"secondary"));chats.append(row)}
  const files=$("project-files");files.replaceChildren();
  if(p&&!p.files.length)files.append(el("p","hint","Aucun fichier."));
  for(const f of p?p.files:[]){const row=el("div","diag-row ok");const t=el("div");t.append(el("strong","",f.name),el("small","",f.kind+" · "+f.chars+" caractères"));
    row.append(t,button("Retirer",async()=>{if(!confirm("Retirer "+f.name+" des connaissances du projet ?"))return;await api("/api/projects/file/remove",{project:p.id,file:f.id});await openProject(p.id)},"secondary"));files.append(row)}
  $("project-search").value="";$("project-search-results").replaceChildren();
  if(!$("project-dialog").open)$("project-dialog").showModal();
}
function projectForm(){return {name:$("project-name").value,description:$("project-description").value,instructions:$("project-instructions").value,
  settings:{model:$("project-model").value,persona:$("project-persona").value,web_mode:$("project-web").value,agent:$("project-agent").value}}}
$("project-new").addEventListener("click",()=>openProject(null).catch(dialogError));
$("project-save").addEventListener("click",async()=>{try{
  const body=projectForm();let p;
  if(proj.id){body.id=proj.id;body.memory=$("project-memory").value;p=await api("/api/projects/update",body)}else p=await api("/api/projects/create",body);
  await loadProjects();await openProject(p.id);showNotice("Projet « "+p.name+" » enregistré.")}catch(e){dialogError(e)}});
$("project-pin").addEventListener("click",async()=>{try{await api("/api/projects/update",{id:proj.id,pinned:!proj.data.pinned});await loadProjects();await openProject(proj.id)}catch(e){dialogError(e)}});
$("project-archive").addEventListener("click",async()=>{try{await api("/api/projects/update",{id:proj.id,archived:!proj.data.archived});await loadProjects();$("project-dialog").close()}catch(e){dialogError(e)}});
$("project-delete").addEventListener("click",async()=>{
  if(!confirm("Supprimer le projet « "+proj.data.name+" » ? Une sauvegarde .zip est gardée."))return;
  const withChats=proj.data.chats.length&&confirm("Supprimer aussi ses "+proj.data.chats.length+" conversation(s) ?\nAnnuler = les garder hors projet.");
  try{const r=await api("/api/projects/delete",{id:proj.id,with_chats:!!withChats});$("project-dialog").close();await loadProjects();await loadChats();showNotice("Projet supprimé. Sauvegarde : "+r.backup)}catch(e){dialogError(e)}});
$("project-export").addEventListener("click",async()=>{try{const r=await api("/api/project/export?id="+proj.id);downloadBlob(r.name,b64ToBlob(r.data))}catch(e){dialogError(e)}});
$("project-chat-new").addEventListener("click",async()=>{try{const d=await api("/api/projects/chat/new",{project:proj.id});$("project-dialog").close();await loadChats();await loadProjects();await selectChat(d.id);applyProjectSettings(proj.id);$("prompt").focus()}catch(e){dialogError(e)}});
$("project-file-add").addEventListener("change",async()=>{
  const input=$("project-file-add");const fails=[];
  for(const f of [...input.files]){try{const big=tooBig(f.size,"fichier");if(big)throw Error(big);$("project-sub").textContent="Lecture de "+f.name+"…";await sendWhole("/api/projects/file/add",{project:proj.id,name:f.name},f,"fichier")}catch(e){fails.push(f.name+" : "+e.message)}}
  input.value="";await openProject(proj.id);await loadProjects();if(fails.length)dialogError(Error(fails.join("\n")))});
$("project-memory-refresh").addEventListener("click",async()=>{const b=$("project-memory-refresh");b.disabled=true;b.textContent="Atlas résume…";
  try{const p=await api("/api/projects/memory/refresh",{id:proj.id,model:$("model").value||"auto"});$("project-memory").value=p.memory}catch(e){dialogError(e)}finally{b.disabled=false;b.textContent="Mettre à jour avec Atlas"}});
let projSearchTimer=null;
$("project-search").addEventListener("input",()=>{clearTimeout(projSearchTimer);projSearchTimer=setTimeout(async()=>{
  const q=$("project-search").value.trim();const out=$("project-search-results");out.replaceChildren();if(q.length<2)return;
  try{const hits=await api("/api/project/search?id="+proj.id+"&q="+encodeURIComponent(q));if(!hits.length)out.append(el("p","","Aucun résultat."));
    for(const h of hits){const b=button((h.role==="user"?"Toi":"Atlas")+" · "+h.title+" : "+h.excerpt,async()=>{$("project-dialog").close();await selectChat(h.chat)},"link-button");out.append(b)}}catch(e){out.textContent=e.message}},300)});
$("project-import-btn").addEventListener("click",()=>$("project-import").click());
$("project-import").addEventListener("change",async()=>{const f=$("project-import").files[0];$("project-import").value="";if(!f)return;
  try{const p=await api("/api/projects/import",{data:await base64File(f)});await loadProjects();await loadChats();await openProject(p.id)}catch(e){dialogError(e)}});
loadProjects().catch(()=>{});

// ----- v0.18.0 : guide « Premiers pas » -----
(()=>{
  const TITLES={modele:"Une IA sur ton PC",niveau:"Sa liberté de parole",enligne:"Des IA gratuites en renfort",objectif:"Ton objectif",examen:"Son premier examen",professeur:"Sa première leçon"};
  const IDEAS=["Apprendre à programmer en Python, pas à pas","Créer un jeu simple avec Unity","M'aider à écrire des e-mails clairs"];
  let data=null,step="",shown="",working=false,note="",timer=0,seen="",sent=false;
  const get=id=>data.steps.find(s=>s.id===id);
  const settled=s=>s.done||s.skipped;
  const text=(t,cls)=>el("p",cls||"",t);
  const result=t=>{const p=text(t,"guide-result");p.prepend(icon("shield-check"));return p};
  const open=(label,id,cls="secondary")=>button(label,()=>$(id).click(),cls);
  const giga=n=>Number(n).toLocaleString("fr-FR",{maximumFractionDigits:1})+" Go";
  const plural=(n,one,many)=>n+" "+(n>1?many:one);
  function progress(value,label){const p=el("progress");if(value!==undefined){p.max=100;p.value=value}p.setAttribute("aria-label",label);return p}

  // Une action du guide : le bouton attend, l'erreur s'affiche dans le guide, puis l'état est relu.
  async function run(path,body,wait){
    working=true;note=wait||"";draw(true);let done="";
    try{const r=await api(path,body||{});done=r.tested||"";sent=path==="/api/guide/objective"}catch(e){done=e.message}
    working=false;note=done;await load(true);refreshStatus();
  }
  const action=(label,path,body,wait,cls="primary")=>{const b=button(label,()=>run(path,body&&body(),wait),cls);b.disabled=working;return b};

  const VIEWS={
    modele(s){
      const out=[text("C'est le cerveau d'Atlas : un programme installé chez toi. Il répond sans Internet, il est gratuit, et ce que tu lui écris reste sur ton PC."),
        text("À savoir : l'IA a des connaissances générales, mais la mémoire d'Atlas est vide au départ. Il ne connaît ni toi, ni tes sujets. Plus tu lui donnes de documents, de sites et de corrections, plus ses réponses te seront utiles.")];
      if(s.done)return [...out,result("C'est prêt : "+(s.name||"ton IA")+" est installée."),
        text("Pour les images, Atlas utilise une autre IA, qui sait voir. « Tout installer » la télécharge avec le reste. Si elle manque, joins une image dans le chat : il te propose de l'installer en un clic."),
        text("Tu peux en avoir plusieurs. « Mes IA installées » montre leur taille, en ajoute avec la disquette et en supprime avec la poubelle rouge."),row(open("Voir mes IA installées","installed-open"),button("J'avais d'autres IA sur un autre PC",()=>window.openManualSheet&&window.openManualSheet("ia-autres-pc"),"link-inline"))];
      if(s.repair)return [...out,text("Atlas prépare ton PC : "+s.repair),progress(undefined,"Préparation en cours")];
      if(!s.connected)return [...out,text("Le moteur qui fait fonctionner l'IA ne tourne pas encore. Le plus simple : « Tout installer » installe le moteur, ton IA et le reste en une fois, après ton accord."),
        row(installAll("primary"),action("Démarrer le moteur","/api/engine/start",null,"Démarrage…","secondary"),open("Vérifier & réparer","diag-open")),
        row(button("Ce qu'Atlas installe sur ton PC",()=>window.openManualSheet&&window.openManualSheet("logiciels-atlas"),"link-inline"),
          button("J'avais déjà Atlas : reprendre mes données exportées",()=>{$("guide-dialog").close();window.openRestore()},"link-inline"))];
      if(s.download.active)return [...out,text((s.download.stage==="telechargement"?"Téléchargement en cours : "+downloadLine(s.download)+".":s.download.text)+" Tu peux continuer le guide pendant ce temps. Si tu fermes Atlas, le téléchargement reprendra à la prochaine ouverture."),progress(s.download.progress,"Téléchargement"),...(s.download.can_cancel?[row(button("Annuler",async()=>{await cancelDownload();load(true)},"secondary"))]:[])];
      if(/^Échec/.test(s.download.text))out.push(text(s.download.text,"notice"));
      if(s.download.can_resume)out.push(row(action("Reprendre le téléchargement","/api/engine/resume",null,"Reprise du téléchargement…")));
      if(!s.suggested)return [...out,text("Atlas n'a pas trouvé d'IA adaptée à la mémoire ou à la place libre de ton PC. Ferme des programmes ou libère de l'espace, puis regarde la liste."),row(open("Voir toutes les IA","catalogue-open","primary"))];
      return [...out,text("Pour ton PC, Atlas te conseille "+s.suggested.id+". Le téléchargement fait environ "+giga(s.suggested.gb)+"."),
        text("« Tout installer » ajoute aussi, d'un seul accord, le moteur d'entraînement et les autres outils d'Atlas, puis termine seul après un redémarrage de Windows."),
        row(action("Installer cette IA","/api/catalogue/install",()=>({backend:"ollama",id:s.suggested.id,confirm:true}),"Lancement du téléchargement…"),installAll("secondary"),open("Voir toutes les IA","catalogue-open"))];
    },
    niveau(s){
      const out=[text("Une IA refuse parfois une question légale par excès de prudence. Le menu « Niveau », derrière « Options » sous ton message, te laisse choisir. Il revient à « Normal » à chaque ouverture d'Atlas."),
        list(["Normal : ton IA habituelle, avec ses refus.","Non censuré : une autre IA locale, dont on a retiré les refus. Elle parle de presque tout sans faire la morale, et signale encore un danger réel.","Extrême : la même IA, sans avertissement ni détour, même sur des sujets crus ou sombres. Réservé aux adultes, avec une confirmation."]),
        text("Ce qui reste protégé, même en « Extrême » :"),
        list(["Atlas demande à l'IA de ne pas aider à causer un tort grave à quelqu'un (armes, virus, piratage) et de refuser tout contenu sexuel impliquant un mineur. C'est une consigne : elle peut parfois ne pas la suivre.",
          "Tes disques et tes logiciels : tout est fermé tant que tu n'ouvres rien dans « Accès d'Atlas ». Des protections y gardent Windows, tes mots de passe et tes fichiers.","Ton PC : le code du Studio tourne dans un espace isolé, chaque connecteur te demande ton accord, et le Labo ne contrôle que ce qui est à toi. Cela évite qu'une IA qui se trompe fasse des dégâts.",
          "Le Professeur, l'explorateur, le Studio, le Labo et l'entraînement gardent l'IA normale."]),
        text("À savoir : sans ses refus, l'IA se trompe plus souvent et ne prévient pas toujours d'un danger. Vérifie ce qui touche à la santé, à l'argent ou à la loi.")];
      if(s.download.active)return [...out,text("Téléchargement en cours : "+downloadLine(s.download)+"."),progress(s.download.progress,"Téléchargement")];
      if(uncensored.on)out.push(result("Le niveau « "+LEVEL_NAMES[uncensored.level]+" » est actif jusqu'à la fermeture d'Atlas."));
      else if(s.done)out.push(result("C'est noté. Tu peux changer de niveau quand tu veux dans le chat."));
      if(!s.connected)return [...out,text("Pour essayer un autre niveau, il faut d'abord le moteur local."),row(go("modele"))];
      if(!s.model)out.push(text("« Non censuré » et « Extrême » demandent un téléchargement adapté à ton PC : Qwen3 "+sizeText(s.recommended)+". Il n'est fait qu'une fois."));
      if(s.stronger&&!s.stronger.installed)out.push(text("Plus forte, si tu veux : "+sizeText(s.stronger)+". Atlas la propose au-dessus de la zone de texte quand un de ces niveaux est actif."));
      const pick=async level=>{await refreshStatus();if(level!==uncensored.level)await chooseLevel(level);if(uncensored.level!==level&&!uncensored.waiting)return load(true);run("/api/guide",{choice:"niveau"})};
      const level=(label,name,cls)=>{const b=button(label,()=>pick(name),cls);b.disabled=working;return b};
      return [...out,row(level(uncensored.on?"Revenir à Normal":"Garder Normal","normal",s.done&&!uncensored.on?"secondary":"primary"),...["libre","extreme"].filter(n=>n!==uncensored.level).map(n=>level("Activer « "+LEVEL_NAMES[n]+" »",n,"secondary")))];
    },
    enligne(s){
      const out=[text("Des organisations prêtent gratuitement des IA plus puissantes que celle de ton PC. Atlas s'en sert surtout comme professeurs. On commence avec OVHcloud, une entreprise française : pas de compte, pas de carte bancaire, rien à payer.")];
      if(s.done&&s.enabled)return [...out,result("Les IA en ligne sont autorisées et l'une d'elles a déjà répondu."),
        text("Dans le chat, ton IA locale reste choisie par défaut. Pour poser une question à une IA en ligne, choisis « Routeur Atlas » dans le menu Modèle."),row(open("Voir les IA en ligne","online-open"))];
      return [...out,text("Ce qui part sur Internet : les questions que tu poses à ces IA et les exercices du Professeur. Tes souvenirs, tes notes et tes conversations avec ton IA locale ne partent pas."),
        text("Le bouton envoie un simple « Bonjour » à OVHcloud. Si l'IA répond, Atlas autorise les IA en ligne. Tu peux tout couper quand tu veux dans « IA en ligne »."),
        row(action("Essayer et autoriser","/api/guide/online",null,"Atlas dit bonjour à OVHcloud…"))];
    },
    objectif(s){
      const out=[text("Dis à ton IA ce que tu veux en faire. Atlas relit ton objectif avant chaque réponse, et le Professeur en tire ses exercices.")];
      if(s.done)out.push(result("Atlas travaille sur : "+s.goals.join(" · ")));
      const field=el("label","field",s.done?"Ajouter un autre objectif":"Ton objectif, en une phrase"),input=el("input");input.id="guide-goal";input.maxLength=300;input.placeholder="Ex. "+IDEAS[0];field.append(input);
      const save=()=>{if(input.value.trim())run("/api/guide/objective",{text:input.value},"Enregistrement…");else input.focus()};
      input.addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();save()}});
      const add=button("Enregistrer cet objectif",save,s.done?"secondary":"primary");add.disabled=working;out.push(field);
      if(!s.done){const ideas=el("div","guide-ideas");ideas.append(el("span","","Des idées :"),...IDEAS.map(t=>button(t,()=>{input.value=t;input.focus()},"secondary")));out.push(ideas)}
      return [...out,row(add,...(s.done?[open("Voir toute la direction","direction-open")]:[])),text("Pour travailler avec un logiciel ou un service, comme Excel ou ta maison connectée, ajoute-lui un plugin. Rien ne s'installe sans ton clic."),row(open("Voir les plugins","plugins-open"))];
    },
    examen(s){
      const out=[text("Avant de faire travailler ton IA, on note son niveau de départ. Elle répond à "+plural(s.questions,"question","questions")+", et Atlas corrige. Plus tard, un autre examen te montrera si elle a progressé. Tout se passe sur ton PC.")];
      if(s.running)return [...out,text((s.message||"Examen en cours")+"… Cela peut durer plusieurs minutes. Tu peux fermer le guide, mais laisse Atlas ouvert."),progress(undefined,"Examen en cours"),row(action("Arrêter","/api/exam/stop",null,"Arrêt…","secondary"))];
      if(s.asked)out.push(result("Note de départ : "+plural(s.good,"bonne réponse","bonnes réponses")+" sur "+s.asked+". Une petite note est normale : elle sert de repère."));
      if(s.why)out.push(text("Le dernier examen n'est pas allé au bout. "+s.why,"notice"));
      if(!get("modele").done)return [...out,text("Il faut d'abord une IA sur ton PC."),row(go("modele"))];
      return [...out,row(...(s.done?[open("Voir le détail","exam-open")]:[action("Commencer l'examen","/api/exam/start",null,"Préparation de l'examen…")]))];
    },
    professeur(s){
      const c=s.counts,total=c.deja_su+c.apprise+c.examen+c.a_trancher;
      const out=[text(s.local?"L'autonomie locale est active : ton IA s'exerce sur des sujets qu'Atlas sait corriger lui-même, sans rien envoyer sur Internet. Dans la discussion, corrige-la quand elle se trompe : Atlas en fait une fiche et un exercice.":"Atlas invente quelques exercices sur ton objectif. Ton IA y répond seule, puis deux IA en ligne donnent leur réponse. Si elles sont d'accord, ton IA retient la correction. Sinon, c'est toi qui choisis. Dans la discussion aussi, corrige-le quand il se trompe : il en fait une fiche et un exercice.")];
      if(s.running)return [...out,text((s.message||"Séance en cours")+"… Cela peut durer plusieurs minutes. Tu peux fermer le guide, mais laisse Atlas ouvert."),progress(undefined,"Séance en cours"),row(action("Arrêter","/api/teacher/stop",null,"Arrêt…","secondary"))];
      if(total){
        const parts=[[c.apprise,"correction apprise","corrections apprises"],[c.deja_su,"exercice déjà su","exercices déjà sus"],[c.examen,"question gardée pour le prochain examen","questions gardées pour le prochain examen"],[c.a_trancher,"réponse que tu dois choisir","réponses que tu dois choisir"]];
        out.push(result("Dernière séance : "+parts.filter(p=>p[0]).map(p=>plural(...p)).join(", ")+"."));
      }else if(s.done)out.push(result("Ton IA a déjà suivi une séance."));
      if(s.why&&!total)out.push(text("La dernière séance n'a rien donné. "+s.why,"notice"));
      if(s.done)return [...out,row(open(c.a_trancher?"Choisir les réponses":"Voir le cahier d'exercices","teacher-open",c.a_trancher?"primary":"secondary"))];
      const missing=["modele",...(s.local?[]:["objectif"])].find(id=>!get(id).done)||(s.obstacle?"enligne":"");
      if(missing)return [...out,text({modele:"Il faut d'abord une IA sur ton PC.",objectif:"Il faut d'abord un objectif.",enligne:"Il faut d'abord autoriser les IA en ligne."}[missing]),row(go(missing))];
      return [...out,row(action("Commencer la séance","/api/teacher/start",null,"Préparation de la séance…"))];
    },
    fin(){
      const left=data.steps.filter(s=>s.skipped);
      return [text(left.length?"Tu as fait le tour. Étapes passées : "+left.map(s=>"« "+TITLES[s.id]+" »").join(", ")+". Tu peux y revenir quand tu veux."
          :"Ton IA est installée, elle a un objectif, une note de départ et une première séance derrière elle."),
        text("Commence par une question simple dans le chat. Ensuite, le plus important est de remplir la mémoire d'Atlas."),
        theme("Remplir sa mémoire","Elle est vide au départ : sur tes sujets, Atlas répond bien mieux après l'avoir nourrie.",[
          "Tes documents : ajoute-les dans « Mémoire locale », ou laisse Atlas lire un dossier dans « Accès d'Atlas ».",
          "Ce que tu sais faire : écris une fiche dans « Mes fiches », ou fais-la préparer par une IA avec le prompt à copier.",
          "Un site ou un forum : colle son lien dans « Apprendre un site ».",
          "Internet : choisis des thèmes dans « Apprentissage web », ou écris « Apprends sur Internet comment… ».",
          "La réparation et l'électronique : télécharge une bibliothèque dans « Savoir technique ».",
          "Ses erreurs : dis-lui quand il se trompe. Il en fait une fiche et un exercice."],
          [["Mémoire locale","memory-open"],["Mes fiches","fiches-open"],["Apprendre un site","site-open"],["Apprentissage web","learning-open"],["Savoir technique","savoir-open"]],true),
        theme("Le laisser agir sur ton PC","Tout est fermé au départ. Tu ouvres ce que tu veux, et tu peux tout refermer.",[
          "« Accès d'Atlas » ouvre un dossier, un disque ou tout le PC. Ses protections gardent Windows, tes mots de passe et tes fichiers.",
          "« Voir l'écran » le laisse regarder une fenêtre et se servir de la souris, dans les logiciels que tu permets.",
          "Un plugin lui apprend un logiciel ou un service, comme Excel.",
          "« Confier un travail » : un but, un dossier, et il agit étape par étape. « À blanc » montre d'abord ce qu'il ferait.",
          "« Tout arrêter », en bas du menu, coupe tout."],
          [["Accès d'Atlas","access-open"],["Plugins","plugins-open"],["Mes ajouts","extras-open"],["Confier un travail","agent-open"]]),
        theme("Créer avec lui","Écris ta demande dans le chat, avec tes mots.",[
          "Un document : PDF, Word, Excel ou archive ZIP.",
          "Une page web : « Crée une page web pour… », puis tu la retouches à la souris.",
          "Une carte électronique : « Crée un PCB qui fait clignoter une LED ».",
          "Un agent pour une demande qui revient souvent : « Crée un agent qui… »."],
          [["Atelier PCB","pcb-open"],["Skills et agents","skills-open"]]),
        theme("Voir et régler ce qu'il fait","",[
          "Demande-lui « Que fais-tu en ce moment ? » ou « Pourquoi ça n'avance pas ? ». « Activité en direct » montre la même chose.",
          "« Journaux » résume ta journée avec Atlas, et garde ce qui a raté.",
          "« Atlas Neural Live » montre en 3D ce qui travaille vraiment.",
          "« Réflexes » montre où passe le temps, et les routes qu'il se crée pour répondre plus vite.",
          "« Créations d'Atlas » liste ce qu'il a fabriqué, à éteindre ou à supprimer.",
          "« Configuration » règle sa puissance et le moment où il apprend.",
          "« Mode Professeur » et « Examen » l'exercent et montrent ses progrès.",
          "« Mini-datacenter » réunit tes autres appareils. Son mode « Intensif » les fait travailler sans temps mort."],
          [["Journaux","journals-open"],["Neural Live","neural-open"],["Réflexes","reflex-open"],["Créations d'Atlas","creations-open"],["Configuration","power-open"],["Mode Professeur","teacher-open"],["Mini-datacenter","parc-open"]]),
        text("Une question ? Le « Manuel » répond avec tes mots, et chaque « i » explique ce qui est à côté."),
        row(button("Aller au chat",()=>{$("guide-dialog").close();$("prompt").focus()},"primary"),open("Ouvrir le manuel","manual-open"))];
    },
  };
  function row(...items){const r=el("div","button-row");r.append(...items);return r}
  function installAll(cls){const b=button("Tout installer",()=>window.openInstallAll&&window.openInstallAll(),cls);b.disabled=working;return b}
  // Un thème de la dernière page : replié, sauf le premier.
  function theme(title,intro,items,links,opened=false){const d=el("details","guide-theme");d.open=opened;d.append(el("summary","",title));if(intro)d.append(text(intro));d.append(list(items),row(...links.map(l=>open(...l))));return d}
  function list(items){const u=el("ul","guide-list");u.append(...items.map(t=>el("li","",t)));return u}
  function go(id){return button("Aller à « "+TITLES[id]+" »",()=>show(id),"primary")}
  function next(){const i=data.steps.findIndex(s=>s.id===step);return ([...data.steps.slice(i+1),...data.steps.slice(0,i)].find(s=>!settled(s))||{id:"fin"}).id}
  function show(id){step=id;note="";draw(true);$("guide-title").focus()}

  function badge(){
    const active=data&&!data.hidden&&!data.finished;
    $("guide-count").textContent=data?data.done+"/"+data.steps.length:"";$("guide-count").classList.toggle("hidden",!active);$("guide-card").classList.toggle("hidden",!active);
    if(active){$("guide-card-text").textContent=data.done?data.done+" sur "+data.steps.length+" étapes faites. Prochaine : "+TITLES[data.steps.find(s=>!settled(s)).id].toLowerCase()+".":"Six étapes simples pour choisir une IA, lui donner un objectif et la faire travailler.";$("guide-card-open").textContent=data.done?"Continuer":"Commencer"}
  }
  function draw(force=false){
    if(!data)return;
    badge();$("guide-note").textContent=note;$("guide-note").classList.toggle("hidden",!note);
    // Ne redessiner que si l'étape a changé : un objectif en cours d'écriture ne doit pas disparaître.
    const key=JSON.stringify([step,working,data.steps]);if(!force&&key===shown)return;shown=key;
    $("guide-steps").replaceChildren(...data.steps.map((s,i)=>{
      const li=el("li"),b=button("",()=>show(s.id),"guide-step"+(s.done?" done":""));
      b.append(el("span","guide-number",s.done?"✓":String(i+1)),el("span","guide-name",TITLES[s.id]));b.setAttribute("aria-label","Étape "+(i+1)+" : "+TITLES[s.id]+(s.done?", faite":s.skipped?", passée":""));
      if(s.id===step)b.setAttribute("aria-current","step");li.append(b);return li;
    }));
    const goal=$("guide-goal"),typed=sent?"":goal?.value,focused=document.activeElement===goal&&goal,caret=goal?.selectionStart;sent=false;
    $("guide-title").textContent=step==="fin"?"C'est parti !":TITLES[step];$("guide-view").replaceChildren(...VIEWS[step](step==="fin"?null:get(step)));
    if($("guide-goal")){if(typed)$("guide-goal").value=typed;if(focused){$("guide-goal").focus();$("guide-goal").setSelectionRange(caret,caret)}}   // effacé seulement une fois enregistré
    const s=step==="fin"?null:get(step),foot=$("guide-foot");foot.replaceChildren();
    if(!s)return;
    const busy=s.running||s.download?.active;
    if(settled(s)||busy)foot.append(button("Étape suivante",()=>show(next()),s.done?"primary":"secondary"));
    else foot.append(button("Passer cette étape",async()=>{try{data=await api("/api/guide",{skip:s.id});show(next())}catch(e){note=e.message;draw()}},"quiet"));
  }
  async function load(force=false){
    try{data=await api("/api/guide")}catch(e){note=e.message;if($("guide-dialog").open){$("guide-note").textContent=note;$("guide-note").classList.remove("hidden")}return}
    if(!step)step=(data.steps.find(s=>!settled(s))||{id:"fin"}).id;
    draw(force);clearTimeout(timer);
    if($("guide-dialog").open&&!working&&data.steps.some(s=>s.running||s.repair||s.download?.active||s.id==="modele"&&!s.connected))timer=setTimeout(()=>load(),2000);
  }
  async function start(){step="";note="";shown="";$("guide-dialog").showModal();await load(true);$("guide-title").focus()}
  $("guide-open").addEventListener("click",start);$("guide-card-open").addEventListener("click",start);
  $("guide-hide").addEventListener("click",async()=>{try{data=await api("/api/guide",{hidden:true});badge();showNotice("Guide masqué. Tu le retrouves dans le menu, sous « Premiers pas ».")}catch(e){popError(e)}});
  // Au retour d'un autre écran (réglages, examen, réparation…), l'étape se met à jour.
  document.querySelectorAll("dialog").forEach(d=>d.addEventListener("close",()=>{clearTimeout(timer);load()}));
  // Le moteur démarre après la page : le compteur suit.
  setInterval(()=>{const now=JSON.stringify([state.status?.connected,state.status?.models?.length]);if(state.status&&now!==seen){seen=now;load()}},2500);
})();

// ----- v0.21.0 : manuel intégré. Fiches et recherche viennent d'Atlas (atlas/manual.py), sans aucun modèle. -----
(()=>{
  const POPULAR=["Quelle est ton IP ?","Quelle IA pour mon PC ?","Atlas est lent","Comment sauvegarder ?","Où mettre ma clé API ?","À quoi sert le contexte ?"];
  let data=null,live=null,timer=0,asked=0,again=null,marking=0;
  const view=$("manual-view"),box=$("manual-question");
  const target=s=>{try{return s.montre?document.querySelector(s.montre):null}catch{return null}};
  const screen=s=>target(s)?.closest("dialog")?.id||(target(s)?"":s.fenetre);
  const text=(t,cls)=>el("p",cls||"",t);
  const link=(id,label)=>button(label||data.fiches[id].titre,()=>sheet(id,true),"manual-link");
  function links(ids){const u=el("ul","manual-links");u.append(...ids.map(id=>{const li=el("li");li.append(link(id));return li}));return u}
  function mark(chapter){$("manual-nav").querySelectorAll("button").forEach(b=>{if(b.dataset.chapter===chapter)b.setAttribute("aria-current","true");else b.removeAttribute("aria-current")})}
  function put(status,...nodes){again=null;$("manual-status").textContent=status;view.replaceChildren(...nodes);view.parentElement.scrollTop=0}

  function card(s){
    const a=el("article","manual-sheet");a.append(el("h3","",s.titre));
    if(s.valeur&&live?.[s.valeur]){const v=el("div","manual-value");v.append(el("span","",live[s.valeur][0]),el("strong","",live[s.valeur][1]));a.append(v)}
    a.append(text(s.texte));
    if(s.image){
      const f=el("figure"),b=el("button","manual-shot"),i=el("img");i.src=s.image;i.addEventListener("load",()=>{i.width=Math.round(i.naturalWidth*Math.min(1/1.6,420/i.naturalHeight))});i.alt="Capture d'exemple : "+s.titre;b.type="button";b.title="Agrandir ou réduire";
      b.append(i);b.addEventListener("click",()=>b.classList.toggle("large"));
      f.append(b,el("figcaption","","Capture d'exemple. Le réglage est entouré en orange ; les valeurs sont fictives."));a.append(f);
    }
    if(s.pourquoi)a.append(el("h4","","Pourquoi"),text(s.pourquoi));
    if(s.comment.length){const o=el("ol");o.append(...s.comment.map(t=>el("li","",t)));a.append(el("h4","","Comment faire"),o)}
    if(canOpen(s)){const r=el("div","button-row");r.append(button("Ouvrir ce réglage",()=>show(s),"primary"));a.append(r)}
    if(s.exemple)a.append(el("h4","","Exemple"),text(s.exemple));
    if(s.conseil)a.append(text(s.conseil,"info-text"));
    return a;
  }
  function sheet(id,focus){
    const s=data.fiches[id];mark(s.chapitre);const nodes=[card(s)];
    if(s.voir.length)nodes.push(el("h4","","Voir aussi"),links(s.voir));
    put("",...nodes);again=()=>sheet(id);if(focus)view.focus({preventScroll:true});
  }
  function chapter(id){const c=data.chapitres.find(x=>x.id===id);mark(id);put(c.fiches.length+" fiches",el("h3","",c.titre),links(c.fiches))}
  function lexicon(){
    mark("lexique");const d=el("dl","manual-words");
    for(const w of data.lexique){const t=el("dt","",w.mot),x=el("dd","",w.texte+" ");x.append(link(w.fiche,"Voir la fiche"));d.append(t,x)}
    put(data.lexique.length+" mots expliqués",el("h3","","Lexique"),d);
  }
  function home(){
    mark("");const ideas=el("div","guide-ideas");ideas.append(...POPULAR.map(q=>button(q,()=>{box.value=q;ask()},"secondary")));
    put("",el("h3","","Que veux-tu savoir ?"),text("Écris ta question comme tu la dirais, même avec des fautes. Le manuel compte "+Object.keys(data.fiches).length+" fiches, avec un exemple et une capture."),ideas);
  }
  async function ask(){
    clearTimeout(timer);const q=box.value.trim(),turn=++asked;if(!data)return;if(!q)return home();
    let r;try{r=await api("/api/manual/search?q="+encodeURIComponent(q))}catch(e){if(turn===asked)put(e.message);return}
    if(turn!==asked)return;                    // une question plus récente est déjà partie
    const nodes=[],found=r.resultats.map(x=>x.id);
    if(r.mot){const w=el("div","manual-value");w.append(el("span","",r.mot.mot),el("strong","",r.mot.texte));nodes.push(w)}
    // Le mot demandé a sa fiche : elle passe devant.
    if(r.mot)found.splice(0,found.length,r.mot.fiche,...found.filter(id=>id!==r.mot.fiche));
    if(!found.length){mark("");return put("Aucune fiche trouvée",text("Le manuel ne contient pas de réponse à cette question. Essaie avec un ou deux mots, par exemple « mémoire » ou « carte graphique », ou choisis un thème."),text("Pour une question générale, demande plutôt dans le chat."))}
    const s=data.fiches[found[0]];mark(s.chapitre);nodes.push(card(s));
    if(found.length>1)nodes.push(el("h4","","Autres fiches proches"),links(found.slice(1)));
    put(found.length>1?found.length+" fiches trouvées, la plus proche en premier":"1 fiche trouvée",...nodes);again=ask;
  }

  // « Ouvrir ce réglage » : ouvre l'écran par son bouton habituel, puis entoure le réglage. Rien n'est modifié.
  const visible=n=>!!n&&n.getClientRects().length>0;
  const tucked=n=>!!n?.closest("#chat-options")&&!n.closest("label.hidden");      // derrière « Options »
  const canOpen=s=>!!s.ouvre&&s.ouvre!=="-"||visible(target(s))||tucked(target(s));
  async function show(s){
    const inside=target(s)?.closest("dialog")||(target(s)?null:$(s.fenetre));
    document.querySelectorAll("dialog[open]").forEach(d=>{if(d!==inside)d.close()});
    const tab=s.ouvre.startsWith("evotab:")?s.ouvre.slice(7):"";
    if(inside&&!inside.open)(tab?document.querySelector(".evo-nav"):$(s.ouvre))?.click();
    if(tab)document.querySelector('.evo-tabs [data-tab="'+tab+'"]')?.click();
    if(s.fenetre==="barre"||!inside)reveal(target(s));
    for(let i=0;i<40;i++){                     // certains écrans se remplissent après leur ouverture
      const n=target(s);
      if(n&&(!inside||inside.open)){
        reveal(n);
        if(visible(n)){flash(s,n);return}
      }
      await new Promise(r=>setTimeout(r,150));
    }
  }
  function flash(s,n){
    const area=n=>n.matches("input,select,textarea")?n.closest("label")||n:n,clear=()=>document.querySelectorAll(".manual-target").forEach(x=>x.classList.remove("manual-target"));
    clear();area(n).scrollIntoView({block:"center"});area(n).classList.add("manual-target");
    if(n.matches("input,select,textarea,button")&&!n.disabled)n.focus({preventScroll:true});
    // Certaines listes sont redessinées pendant ce temps : le cadre suit le nouvel élément.
    clearInterval(marking);const end=Date.now()+6000;
    marking=setInterval(()=>{if(Date.now()>end){clearInterval(marking);return clear()}if(!n.isConnected&&(n=target(s)||n).isConnected)area(n).classList.add("manual-target")},200);
  }

  async function open(from){
    $("manual-dialog").showModal();
    try{
      if(!data){
        data=await api("/api/manual");
        const nav=(id,label,fn)=>{const b=button(label,()=>{clearTimeout(timer);asked++;box.value="";fn()});b.dataset.chapter=id;return b};
        $("manual-nav").append(...data.chapitres.map(c=>nav(c.id,c.titre,()=>chapter(c.id))),nav("lexique","Lexique",lexicon));
      }
      box.value="";asked++;
      const ids=from?Object.values(data.fiches).filter(s=>screen(s)===from).map(s=>s.id):[];
      if(ids.length){mark("");put(ids.length>1?ids.length+" fiches":"1 fiche",el("h3","","Aide de cet écran"),links(ids))}else{home();box.focus()}
      live=await api("/api/manual/live");if(again)again();   // une fiche déjà affichée reçoit la valeur de ce PC
    }catch(e){put(e.message)}
  }
  $("manual-open").addEventListener("click",()=>open());
  window.openManualSheet=async id=>{await open();if(data&&data.fiches[id])sheet(id,true)};
  $("manual-form").addEventListener("submit",e=>{e.preventDefault();ask()});
  box.addEventListener("input",()=>{clearTimeout(timer);timer=setTimeout(ask,180)});
  // Un bouton « Manuel » en haut de chaque écran ouvre directement ses fiches.
  document.querySelectorAll("dialog").forEach(d=>{
    if(["manual-dialog","install-dialog"].includes(d.id))return;const close=d.querySelector(".dialog-header [data-close]");if(!close)return;
    const b=iconButton("book-open","Manuel",()=>open(d.id),"manual-help");b.title="Ouvrir l'aide de cet écran";close.after(b);   // affiché avant la croix (style.css), qui garde le premier focus
  });
})();

// ----- v0.17.2 : résultat de la dernière mise à jour (petits défauts signalés, ou retour à l'ancienne version) -----
(()=>{
  const hide=()=>$("update-banner").classList.add("hidden");
  function render(r){
    if(!r||!r.state)return hide();
    const back=r.state==="annulee";const list=r.warnings||[];
    $("update-banner-title").textContent=back?"La mise à jour "+r.version+" a été annulée":"Atlas est passé en version "+r.version;
    $("update-banner-text").textContent=back?r.reason+" Atlas est revenu à la version "+r.previous+" : tu peux l'utiliser normalement.":
      "L'essentiel fonctionne. "+(list.length>1?list.length+" petites vérifications ont échoué, ces fonctions peuvent mal marcher :":"Une petite vérification a échoué, cette fonction peut mal marcher :");
    $("update-banner-list").replaceChildren(...(back?[]:list).map(w=>el("li","",w)));
    $("update-banner-log").textContent=r.detail||"";$("update-banner-details").classList.toggle("hidden",!r.detail);
    $("update-banner").classList.remove("hidden");
  }
  $("update-banner-close").addEventListener("click",()=>{hide();api("/api/update/seen",{}).catch(popError)});
  api("/api/update").then(render).catch(()=>{});
})();
// Charge de ce PC en direct (CPU, GPU, RAM, VRAM) : mesurée seulement quand la fenêtre est visible.
(()=>{
  const go=n=>n.toLocaleString("fr-FR",{maximumFractionDigits:1});
  function show(id,percent,detail,title){
    const n=$("load-"+id),known=typeof percent==="number",value=known?Math.round(percent):0;
    n.querySelector("strong").textContent=known?value+" %":"—";
    n.querySelector("b").style.width=value+"%";
    n.querySelector("small").textContent=detail||"";
    n.classList.toggle("high",value>=90);
    n.title=title;
    if(known)n.setAttribute("aria-valuenow",value);else n.removeAttribute("aria-valuenow");
    n.setAttribute("aria-valuetext",known?value+" %"+(detail?", "+detail:""):"non mesurable");
  }
  const size=(used,total)=>typeof used==="number"&&total?go(used)+" / "+go(total)+" Go":"";
  let loading=false;
  async function refresh(){
    if(loading||document.hidden)return;loading=true;
    try{
      const s=await api("/api/load"),g=s.gpus[0];
      show("cpu",s.cpu.percent,s.cpu.threads+" threads","Processeur");
      show("ram",s.ram.percent,size(s.ram.used,s.ram.total),"Mémoire vive");
      // Plusieurs cartes : la plus grosse est affichée, toutes sont dans l'infobulle.
      const list=f=>s.gpus.length?s.gpus.map(c=>c.name+" : "+f(c)).join("\n"):"Aucune carte graphique mesurable";
      show("gpu",g?.percent,g?.name.replace(/^(AMD |NVIDIA |Intel\(R\) )/,"")||"",list(c=>c.percent===null?"non mesurable":Math.round(c.percent)+" %"));
      show("vram",g?.vram_percent,g?size(g.vram_used,g.vram_total):"",list(c=>size(c.vram_used,c.vram_total)||"non mesurable"));
    }catch{for(const id of ["cpu","gpu","ram","vram"])show(id,null,"","Mesure indisponible")}
    finally{loading=false}
  }
  refresh();setInterval(refresh,2000);document.addEventListener("visibilitychange",refresh);
})();
// v0.22.0 : activité en direct. Rien n'est demandé au serveur quand l'écran est fermé.
(()=>{
  const log=$("activity-log");let last=0,loading=false;
  async function refresh(){
    if(loading||document.hidden||!$("activity-dialog").open)return;loading=true;
    try{
      const r=await api("/api/activity?after="+last),bottom=log.scrollHeight-log.scrollTop-log.clientHeight<30;
      for(const x of r.rows){
        const row=el("div","activity-row "+x.kind);
        row.append(el("time","",new Date(x.time*1000).toLocaleTimeString("fr-FR")),el("b","",r.kinds[x.kind]),el("span","",x.text));log.append(row);
      }
      last=r.last;while(log.children.length>500)log.firstChild.remove();
      if(bottom&&r.rows.length)log.scrollTop=log.scrollHeight;
      $("activity-window").classList.toggle("hidden",!r.window.available);
      $("activity-window-open").disabled=r.window.open;$("activity-window-open").textContent=r.window.open?"Fenêtre noire ouverte":"Ouvrir la fenêtre noire";
      $("activity-at-start").checked=r.window.at_start;
    }catch(e){}finally{loading=false}
  }
  $("activity-open").addEventListener("click",()=>{$("activity-dialog").showModal();log.scrollTop=log.scrollHeight;refresh()});
  $("activity-window-open").addEventListener("click",()=>api("/api/activity/window",{open:true}).then(refresh).catch(dialogError));
  $("activity-at-start").addEventListener("change",()=>api("/api/activity/config",{at_start:$("activity-at-start").checked}).catch(dialogError));
  setInterval(refresh,1000);
})();

// v0.30.0 : menu à 7 entrées, thème, Mode expert et « Tout arrêter ».
/** Rend visible un élément rangé : groupes du menu, « Plus d'outils », « Options » du message, « Réglages avancés ». */
function reveal(n){
  if(!n)return;
  for(let d=n.closest("details");d;d=d.parentElement.closest("details"))d.open=true;
  n.closest(".nav-children")?.classList.toggle("more",!!n.closest(".nav-advanced")||n.closest(".nav-children").classList.contains("more"));
  if(n.closest("#chat-options"))chatOptions(true);
}
/** Ramène à la discussion et le montre : fenêtres fermées, bas de la conversation, zone de texte encadrée un instant. */
function goToChat(){
  document.querySelectorAll("dialog[open]").forEach(d=>d.close());
  const box=$("prompt").closest(".composer"),list=$("messages");
  list.scrollTop=list.scrollHeight;box.scrollIntoView({block:"nearest"});$("prompt").focus();
  box.classList.add("here");clearTimeout(goToChat.timer);goToChat.timer=setTimeout(()=>box.classList.remove("here"),1600);
}
/** Options du message : ouvertes par leur bouton, recachées dès qu'on revient au message ou ailleurs. */
function chatOptions(open){
  $("chat-options").classList.toggle("hidden",!open);$("options-toggle").setAttribute("aria-expanded",open);
  $("options-label").textContent=open?"Cacher":"Options";optionsNow();
}
/** Résumé à côté du bouton : l'IA, puis seulement ce qui a été changé. */
function optionsNow(){
  const name=id=>$(id).selectedOptions[0]?.textContent||"",on=id=>$(id).checked,out=[];
  const level=$("freedom").value!=="normal";
  out.push(level?name("freedom"):name("model").replace(" (matériel)",""));
  const web={on:"Internet forcé",deep:"Recherche approfondie",off:"Sans Internet"}[$("web-mode").value];if(web)out.push(web);
  if(on("use-think"))out.push("Réflexion");else if(!on("use-think-auto"))out.push("Sans réflexion");
  if(!on("use-memory"))out.push("Sans mémoire");
  if($("persona").value!=="general")out.push(name("persona"));
  if($("reply-style").value!=="normal")out.push("Style "+name("reply-style").toLowerCase());
  if($("chat-agent").value==="none")out.push("Sans agent");else if($("chat-agent").value!=="auto")out.push("Agent "+name("chat-agent"));
  if(!on("use-skills"))out.push("Sans skills");
  if(!on("use-connectors")&&!$("use-connectors-wrap").classList.contains("hidden"))out.push("Sans connecteurs");
  if(on("use-team"))out.push("Travail à plusieurs");
  if(on("use-experts"))out.push("Experts réseau");
  const text=$("chat-options").classList.contains("hidden")?out.filter(Boolean).join(" · "):"";
  if($("options-now").textContent!==text)$("options-now").textContent=$("options-now").title=text;
}
(()=>{
  const root=document.documentElement,expert=()=>root.dataset.expert==="1";
  const openPanels=()=>document.querySelectorAll("details.expert").forEach(d=>{d.open=expert()});
  const box=$("chat-options"),toggle=$("options-toggle"),shown=()=>!box.classList.contains("hidden");
  toggle.onclick=()=>chatOptions(!shown());
  box.addEventListener("change",optionsNow);
  // En capture : un bouton qui ouvre les options (manuel, fiche d'agent) passe après cette fermeture.
  document.addEventListener("click",e=>{if(shown()&&!box.contains(e.target)&&!toggle.contains(e.target))chatOptions(false)},true);
  $("prompt").addEventListener("input",()=>{if(shown())chatOptions(false)});
  for(const n of [box,toggle])n.addEventListener("keydown",e=>{if(e.key==="Escape"&&shown()){e.preventDefault();e.stopPropagation();chatOptions(false);toggle.focus()}});
  optionsNow();
  document.querySelectorAll(".nav-more").forEach(b=>{const label=b.textContent;b.setAttribute("aria-expanded","false");b.onclick=()=>{const open=b.parentElement.classList.toggle("more");b.setAttribute("aria-expanded",open);b.textContent=open?"Moins d'outils":label}});
  // Le groupe ouvert reste entier à l'écran, même en bas du menu.
  document.querySelectorAll(".nav-group-item>summary").forEach(b=>b.addEventListener("click",()=>setTimeout(()=>{if(b.parentElement.open)b.parentElement.scrollIntoView({block:"center"})},0)));
  $("chat-open").onclick=()=>{$("chat-open").closest("details").open=false;goToChat()};
  // Une pastille cachée dans un groupe fermé reste signalée par un point.
  const dots=()=>document.querySelectorAll(".nav-group-item").forEach(g=>{
    const waiting=["guide-count","teacher-count","diag-count","agent-count","reflex-count"].some(id=>{const n=$(id);return n&&g.contains(n)&&!n.classList.contains("hidden")&&n.textContent&&n.textContent!=="0"});
    g.querySelector(".nav-dot").classList.toggle("hidden",!waiting||g.open);
  });
  new MutationObserver(dots).observe(document.querySelector(".nav-group"),{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:["open"]});dots();
  openPanels();
  async function save(change){
    try{
      const c=await api("/api/interface",change),look=c.theme==="auto"?{}:$("theme-"+c.theme).closest("label").querySelector("i").dataset;
      for(const k of ["theme","palette"])if(look[k]&&look[k]!=="classique")root.dataset[k]=look[k];else delete root.dataset[k];
      if(c.expert)root.dataset.expert="1";else delete root.dataset.expert;
      if("expert" in change)openPanels();
    }catch(e){dialogError(e)}
  }
  $("interface-open").onclick=async()=>{
    $("interface-dialog").showModal();
    try{const c=await api("/api/interface");$("theme-"+c.theme).checked=true;$("interface-expert").checked=c.expert}catch(e){dialogError(e)}
  };
  $("interface-theme").onchange=e=>save({theme:e.target.value});
  $("interface-expert").onchange=e=>save({expert:e.target.checked});
  $("stop-all").onclick=async()=>{const b=$("stop-all");b.disabled=true;showNotice(await stopOrResume());b.disabled=false};
})();

// v0.31.0 : « Qui fait quoi ».
(()=>{
  function draw(d){
    $("router-enabled").checked=d.enabled;
    const own=state.status?.default_model;
    $("router-note").textContent=own?"Ton IA par défaut, "+own+", répond à tous les sujets auxquels tu n'as pas donné d'IA.":"";
    $("router-domains").replaceChildren(...d.domains.map(r=>{
      const l=el("label","router-row"),s=el("select");
      s.append(new Option("Atlas choisit"+(r.auto&&!own&&d.enabled?" : "+r.auto:""),""),...r.models.map(m=>new Option(m,m)));
      s.value=r.choice;s.disabled=!d.enabled&&r.id!=="images"||!r.models.length;s.title="IA qui répond aux demandes « "+r.label+" »";
      s.onchange=()=>send({domain:r.id,model:s.value});l.append(el("span","",r.label),s);return l;
    }));
  }
  async function send(change){try{draw(await api("/api/router",change))}catch(e){dialogError(e);load()}}
  async function load(){try{draw(await api("/api/router"))}catch(e){$("router-note").textContent=e.message}}
  $("router-open").onclick=()=>{$("router-dialog").showModal();$("router-result").textContent="";load()};
  $("router-enabled").onchange=e=>send({enabled:e.target.checked});
  $("router-form").addEventListener("submit",async e=>{
    e.preventDefault();const out=$("router-result");
    try{const r=await api("/api/router/try",{text:$("router-text").value});out.textContent="Sujet : "+r.label+". "+r.model+" répondrait ("+r.why+")."}catch(x){out.textContent=x.message}
  });
})();

// v0.32.0 : rangement des fichiers et protection du PC.
async function loadPlaces(){
  if(!$("storage-dialog").open)return;
  try{
    const d=await api("/api/storage");
    $("places-warning").textContent=d.missing;$("places-warning").classList.toggle("hidden",!d.missing);
    $("places-list").replaceChildren(...d.places.map(p=>{
      const row=el("div","note-item installed-row"),t=el("div");t.append(el("strong","",p.label),el("small","",p.path||"Pas encore choisi"));
      if(p.there)t.append(el("small","",[p.used_gb===null?"":goText(p.used_gb)+" utilisés",goText(p.free_gb)+" libres",p.kind==="local"?"":"disque "+p.kind].filter(Boolean).join(" · ")));
      else if(p.path)t.append(el("small","","Dossier absent pour l'instant"));
      t.append(el("small","",p.note));row.append(t);return row;
    }));
    const old=$("move-old");old.replaceChildren();
    if(d.old&&!d.job.active)old.append(el("p","hint","Ancienne copie : "+d.old.path+" ("+goText(d.old.gb)+")."),button("Effacer l'ancienne copie",async()=>{
      if(!confirm("Effacer les IA de "+d.old.path+" ? Elles sont déjà dans le nouveau dossier. Un autre programme qui les utilisait là ne les trouvera plus."))return;
      try{const r=await api("/api/storage/erase-old",{confirm:true});$("move-text").textContent=goText(r.freed_gb)+" libérés."+(r.kept?" "+r.kept+" fichier(s) gardé(s), car ils ne sont pas dans le nouveau dossier.":"");loadPlaces()}catch(e){dialogError(e)}},"secondary"));
    $("fast-panel").classList.toggle("hidden",!d.fast.length);
    $("fast-list").replaceChildren(...d.fast.map(f=>{const row=el("div","note-item installed-row"),t=el("div");t.append(el("strong","",f.name),el("small","",goText(f.gb)+" · "+(f.copied?"copie rapide sur ce PC":"disque "+f.kind)));
      const b=button(f.copied?"Retirer la copie":"Copier sur ce PC",async()=>{try{await api("/api/storage/fast",{name:f.name,on:!f.copied});f.copied?loadPlaces():followMove()}catch(e){dialogError(e)}});b.disabled=d.job.active;row.append(t,b);return row}));
    if(d.job.active)followMove();else if(d.job.text)$("move-text").textContent=d.job.text;
  }catch(e){$("move-text").textContent=e.message}
}
let following=false;
async function followMove(){
  if(following)return;following=true;$("move-cancel").classList.remove("hidden");$("move-progress").classList.remove("hidden");$("move-go").disabled=true;
  for(;;){
    let j;try{j=await api("/api/storage/job")}catch(e){j={active:true,text:"Atlas ne répond pas…",progress:0}}
    $("move-text").textContent=j.text;$("move-bar").value=j.progress;if(!j.active)break;
    await new Promise(r=>setTimeout(r,700));
  }
  following=false;$("move-cancel").classList.add("hidden");$("move-progress").classList.add("hidden");$("move-go").disabled=false;loadPlaces();
}
$("move-form").addEventListener("submit",async e=>{
  e.preventDefault();const folder=$("move-path").value.trim();if(!folder)return;
  if(!confirm("Déplacer toutes les IA d'Ollama dans "+folder+" ? Tu peux continuer à discuter pendant la copie. Le moteur redémarre à la fin."))return;
  try{await api("/api/storage/move",{folder,confirm:true});followMove()}catch(x){$("move-text").textContent=x.message}
});
$("move-cancel").onclick=()=>api("/api/storage/cancel",{}).catch(dialogError);
(()=>{
  function draw(d,fill){
    const c=d.config,rows=[["Carte graphique",d.now.gpu_c,"°C"],["Processeur",d.now.cpu_c,"°C"],["Mémoire vive libre",d.now.ram_gb,"Go"]];
    $("protection-now").replaceChildren(...rows.map(([n,v,u])=>{const m=el("div","metric");m.append(el("strong","",v==null?"Non lisible":v.toLocaleString("fr-FR")+" "+u),el("small","",n));return m}));
    $("protection-alert").textContent=d.alert?"Dernier arrêt, le "+new Date(d.alert.at*1000).toLocaleString("fr-FR")+". "+d.alert.text:"Atlas n'a rien eu à arrêter depuis son ouverture.";
    if(fill){$("protection-enabled").checked=c.enabled;$("protection-gpu").value=c.gpu_c;$("protection-cpu").value=c.cpu_c;$("protection-ram").value=c.ram_gb}
  }
  async function load(fill){if($("protection-dialog").open)try{draw(await api("/api/protection"),fill)}catch(e){$("protection-alert").textContent=e.message}}
  function calm(d){
    $("fluidity-mode").value=d.config.background;$("fluidity-mode").disabled=!d.available;
    $("fluidity-now").textContent=!d.available?"Atlas ne sait mesurer ton activité que sous Windows : ici, rien n'attend.":d.config.background==="pleine"?"Les tâches de fond n'attendent pas : Windows peut ramer.":d.in_use?"Tu te sers du PC : les tâches de fond attendent.":"Le PC est libre : les tâches de fond peuvent travailler.";
  }
  const fluid=data=>api("/api/fluidity",data).then(calm).catch(e=>{$("fluidity-now").textContent=e.message});
  $("protection-open").onclick=()=>{$("protection-dialog").showModal();load(true);fluid()};
  $("fluidity-mode").onchange=()=>fluid({background:$("fluidity-mode").value});
  setInterval(()=>load(false),4000);
  $("protection-form").addEventListener("submit",async e=>{
    e.preventDefault();
    try{draw(await api("/api/protection",{enabled:$("protection-enabled").checked,gpu_c:$("protection-gpu").value,cpu_c:$("protection-cpu").value,ram_gb:$("protection-ram").value}),true);$("protection-alert").textContent="Limites enregistrées."}
    catch(x){$("protection-alert").textContent=x.message}
  });
})();

// v0.33.0 : Laboratoire neuronal.
(()=>{
  const VERDICT={mieux:["Nettement mieux",""],equivalent:["À peu près pareil"," off"],regression:["Moins bien"," warn"]},STATE={en_attente:"En attente",en_cours:"En cours",interrompu:"Interrompu",echec:"Échec"};
  const KIND={alleger:"Allégée",melanger:"Mélange",couches:"Raccourcie",tester:"Comparaison"},TOOL={integre:["Intégré",""],ailleurs:["Ailleurs dans Atlas"," off"],etudie:["Étudié, pas installé"," off"]};
  const short=n=>n.split("/").pop();let data=null,busy=false;
  const say=e=>{$("neurolab-text").textContent=e.message||String(e)};
  function fields(){
    const k=$("neurolab-kind").value,on=(id,ok)=>$(id).classList.toggle("hidden",!ok),serie=$("neurolab-serie").checked&&k!=="tester";
    on("neurolab-second-field",k==="melanger"||k==="tester");on("neurolab-format-field",k==="alleger"&&!serie);on("neurolab-part-field",k==="melanger"&&!serie);
    on("neurolab-method-field",k==="melanger");on("neurolab-layers-field",k==="couches"&&!serie);on("neurolab-serie-field",k!=="tester");
    $("neurolab-source-label").textContent=k==="tester"?"IA d'origine":"IA de départ";seconds();
  }
  function choose(id,rows,empty){
    const box=$(id),old=box.value;box.replaceChildren(...rows.map(m=>{const o=el("option","",short(m.name)+" · "+goText(m.gb));o.value=m.name;return o}));
    if(!rows.length){const o=el("option","",empty);o.value="";box.append(o)}
    if(rows.some(m=>m.name===old))box.value=old;
  }
  function seconds(){
    if(!data)return;
    const first=data.models.find(m=>m.name===$("neurolab-source").value),mix=$("neurolab-kind").value==="melanger";
    choose("neurolab-second",data.models.filter(m=>m.ok&&first&&m.name!==first.name&&(!mix||(m.arch===first.arch&&m.tensors===first.tensors))),mix?"Aucune IA de la même famille et de la même taille":"Aucune autre IA");
    if(first&&first.blocks)$("neurolab-layers").max=Math.max(1,Math.floor(first.blocks/4));
  }
  const act=(path,body)=>async()=>{try{await api("/api/neurolab/"+path,body);path==="adopt"||path==="recheck"?follow():await load()}catch(e){say(e)}};
  function line(r){
    const row=el("div","note-item installed-row neurolab-row"),t=el("div"),head=el("div","neurolab-head");
    head.append(el("strong","",r.kind==="tester"?short(r.source)+" et "+short(r.second):short(r.source)+" · "+r.recipe));
    if(r.verdict)head.append(el("span","pill"+VERDICT[r.verdict.kind][1],VERDICT[r.verdict.kind][0]));else head.append(el("span","pill off",STATE[r.state]||r.state));
    if(r.best)head.append(el("span","pill","Meilleure variante"));if(r.adopted)head.append(el("span","pill","Par défaut"));
    t.append(head,el("small","",KIND[r.kind]+" · "+new Date(r.created*1000).toLocaleString("fr-FR",{dateStyle:"short",timeStyle:"short"})+(r.second&&r.kind==="melanger"?" · avec "+short(r.second):"")));
    if(r.verdict){
      const table=el("table","neurolab-table"),add=(tag,cells)=>{const tr=el("tr");cells.forEach((c,i)=>tr.append(el(i?tag:"th","",c)));table.append(tr)};
      const nb=v=>v==null?"–":v.toLocaleString("fr-FR");
      add("th",["","Originale",r.kind==="tester"?"Seconde IA":"Variante"]);
      add("td",["Bonnes réponses",r.before.good+" / "+r.before.asked,r.after.good+" / "+r.after.asked]);
      for(const k of Object.keys(r.before.topics)){const a=r.before.topics[k],b=r.after.topics[k]||[0,0];add("td",[k,a[0]+" / "+a[1],b[0]+" / "+b[1]])}
      add("td",["Taille",goText(r.source_gb),goText(r.gb)]);add("td",["Vitesse (tokens par seconde)",nb(r.before.speed),nb(r.after.speed)]);
      add("td",["Refus inutiles, hors note",r.before.refused+" / 6",r.after.refused+" / 6"]);
      const d=el("details","neurolab-detail");d.append(el("summary","","Voir le détail"),table);
      const wrong=el("div");d.append(wrong);d.addEventListener("toggle",async()=>{if(!d.open||wrong.childNodes.length)return;try{const x=await api("/api/neurolab/detail",{id:r.id});
        for(const [title,list] of [["Questions perdues",x.lost],["Questions gagnées",x.gained]])if(list.length)wrong.append(el("p","hint",title+" : "+list.join(" | ")));
        if(!x.lost.length&&!x.gained.length)wrong.append(el("p","hint","Les deux IA réussissent et ratent les mêmes questions."))}catch(e){say(e)}});
      t.append(el("small","",r.after.good+" bonnes réponses sur "+r.after.asked+", contre "+r.before.good+" pour l'originale · "+goText(r.gb)+" au lieu de "+goText(r.source_gb)),d);
    }
    if(r.note)t.append(el("small","",r.note));if(!r.there&&r.name)t.append(el("small","","Fichier effacé : il reste le résultat."));
    const b=el("div","button-row"),put=(label,title,fn)=>{const x=button(label,fn);x.title=title;x.disabled=busy;b.append(x)};
    if(r.verdict&&r.there&&r.kind!=="tester"&&!r.adopted&&r.verdict.kind!=="regression")put("Adopter","La met par défaut, puis la vérifie en service",async()=>{if(confirm("Mettre "+short(r.name)+" par défaut ? Atlas la teste ensuite en service et remet l'IA actuelle si elle est moins bonne."))act("adopt",{id:r.id,confirm:true})()});
    if(r.there)put(r.verdict?"Refaire les épreuves":"Passer les épreuves","Utile après une mise à jour du moteur",act("recheck",{id:r.id}));
    if(!r.adopted)put("Supprimer","Efface la variante et son résultat",async()=>{if(confirm("Supprimer cet essai"+(r.there&&r.name?" et le fichier de la variante":"")+" ? L'IA de départ n'est pas touchée."))act("delete",{id:r.id,confirm:true})()});
    t.append(b);row.append(t);return row;
  }
  async function load(){
    if(!$("neurolab-dialog").open)return;
    try{
      data=await api("/api/neurolab");busy=data.job.active;
      const ready=data.models.filter(m=>m.ok);choose("neurolab-source",ready,"Aucune IA utilisable");fields();
      $("neurolab-go").disabled=busy||!ready.length||!data.possible;
      $("neurolab-list").replaceChildren(...(data.rows.length?data.rows.map(line):[el("p","hint","Aucun essai pour l'instant. Commence par alléger une petite IA : c'est le plus rapide.")]));
      const a=$("neurolab-adopted");a.replaceChildren();a.classList.toggle("hidden",!data.adopted);
      if(data.adopted){const t=el("div");t.append(el("strong","",short(data.adopted.name)+" est ton IA par défaut"),el("small","",data.adopted.checked?"Vérifiée en service.":"Vérification en service pas encore terminée."));const b=button("Revenir à l'IA précédente",act("restore",{}));b.title="Remet l'IA par défaut d'avant. La variante n'est pas effacée";b.disabled=busy;a.append(t,b)}
      $("neurolab-tidy").classList.toggle("hidden",!data.rows.some(r=>r.kind!=="tester"&&r.there&&!r.best&&!r.adopted));$("neurolab-tidy").disabled=busy;
      $("neurolab-tools").replaceChildren(...data.tools.map(x=>{const row=el("div","note-item installed-row"),t=el("div"),h=el("div","neurolab-head");h.append(el("strong","",x.name),el("span","pill"+TOOL[x.state][1],TOOL[x.state][0]));t.append(h,el("small","",x.text));const l=el("a","","Site officiel");l.href=x.url;l.target="_blank";l.rel="noopener noreferrer";row.append(t,l);return row}));
      if(data.job.active)follow();else if(data.job.text)$("neurolab-text").textContent=data.job.text;
      else $("neurolab-text").textContent=data.possible?ready.length?"L'IA de départ n'est jamais modifiée. Tu peux continuer à discuter pendant l'essai.":"Installe d'abord une IA dans « Catalogue IA ».":"Le second moteur n'existe pas pour ce type d'ordinateur : le labo ne peut pas travailler ici.";
    }catch(e){say(e)}
  }
  let following=false;
  async function follow(){
    if(following)return;following=true;busy=true;$("neurolab-stop").classList.remove("hidden");$("neurolab-progress").classList.remove("hidden");$("neurolab-go").disabled=true;
    document.querySelectorAll("#neurolab-results button:not(.info)").forEach(b=>b.disabled=true);
    for(;;){
      let j;try{j=await api("/api/neurolab/job")}catch(e){j={active:true,text:"Atlas ne répond pas…",progress:0}}
      $("neurolab-text").textContent=j.text;$("neurolab-bar").value=j.progress;if(!j.active)break;
      await new Promise(r=>setTimeout(r,800));
    }
    following=false;$("neurolab-stop").classList.add("hidden");$("neurolab-progress").classList.add("hidden");load();
  }
  $("neurolab-open").onclick=()=>{$("neurolab-dialog").showModal();load()};
  $("neurolab-kind").onchange=fields;$("neurolab-serie").onchange=fields;$("neurolab-source").onchange=seconds;
  $("neurolab-form").addEventListener("submit",async e=>{
    e.preventDefault();const k=$("neurolab-kind").value;
    const value=k==="alleger"?$("neurolab-format").value:k==="melanger"?Number($("neurolab-part").value):Number($("neurolab-layers").value);
    try{await api("/api/neurolab/start",{kind:k,source:$("neurolab-source").value,second:$("neurolab-second").value,value,method:$("neurolab-method").value,serie:$("neurolab-serie").checked});follow()}catch(x){say(x)}
  });
  $("neurolab-stop").onclick=()=>api("/api/neurolab/cancel",{}).catch(say);
  $("neurolab-tidy").onclick=async()=>{if(!confirm("Effacer les variantes qui ne sont ni la meilleure ni ton IA par défaut ? Leurs résultats restent dans la liste."))return;try{const r=await api("/api/neurolab/tidy",{confirm:true});await load();$("neurolab-text").textContent=goText(r.freed_gb)+" libérés."}catch(e){say(e)}};
})();

// v0.35.0 : Atelier PCB. L'IA écrit une description, Atlas la vérifie, KiCad dessine et contrôle.
const pcb=(()=>{
  const STATE={a_corriger:["À corriger"," warn"],a_fabriquer:["Pas encore fabriqué"," off"],erreurs:["Carte avec erreurs"," warn"],pret:["Prêt à fabriquer",""]};
  const PICTURES={"schema.svg":"Schéma","carte-3d.png":"Carte en 3D","carte-dessus.png":"Dessus","carte-dessous.png":"Dessous","pistes-dessus.svg":"Pistes du dessus","pistes-dessous.svg":"Pistes du dessous"};
  const COLORS=["#1a8a7a","#e07a3f","#3d7bd9","#b8901a","#8e5cc5","#d0516b"];
  let data=null,open=null,busy=false,following=false,job={active:false,text:"",progress:0,project:""},photo=null,shown="carte-3d.png",dirty=false;
  const show=(id,on)=>$(id).classList.toggle("hidden",!on);
  const say=e=>{const t=e&&e.message||String(e||"");$("pcb-text").textContent=t;show("pcb-text",!!t)};
  const volts=v=>v.toLocaleString("fr-FR",{maximumFractionDigits:Math.abs(v)<0.1&&v?3:2})+" V";
  const amps=a=>a>=1?a.toLocaleString("fr-FR",{maximumFractionDigits:2})+" A":(a*1000).toLocaleString("fr-FR",{maximumFractionDigits:1})+" mA";
  const seconds=t=>!t?"0":t>=1?t.toLocaleString("fr-FR",{maximumFractionDigits:2})+" s":t>=1e-3?(t*1e3).toLocaleString("fr-FR",{maximumFractionDigits:1})+" ms":(t*1e6).toLocaleString("fr-FR",{maximumFractionDigits:0})+" µs";
  const notes=(rows,cls)=>{const u=el("ul","pcb-notes"+(cls?" "+cls:""));u.append(...rows.map(t=>el("li","",t)));return u};
  const act=fn=>async e=>{e&&e.preventDefault&&e.preventDefault();try{say("");await fn()}catch(x){say(x)}};
  const table=(head,rows)=>{const t=el("table","neurolab-table"),add=(tag,cells)=>{const tr=el("tr");tr.append(...cells.map(c=>el(tag,"",c)));t.append(tr)};add("th",head);rows.forEach(r=>add("td",r));return t};

  // Les images demandent la clé de la session, comme le reste : elles sont lues, puis affichées.
  const pictures=new Map();
  async function paint(img,id,name,version){
    const want=id+"/"+name+"/"+(version||"");img.dataset.want=want;
    if(version&&pictures.has(want)){img.src=pictures.get(want);return}
    img.removeAttribute("src");
    try{
      const r=await fetch("/api/pcb/image?id="+id+"&nom="+encodeURIComponent(name),{headers:{"X-Local-Token":token}});if(!r.ok)throw Error("Cette image manque.");
      const b=await r.blob(),data="data:"+b.type+";base64,"+await base64File(b);if(version){if(pictures.size>40)pictures.clear();pictures.set(want,data)}if(img.dataset.want===want)img.src=data;
    }catch(e){img.alt=e.message}
  }

  // ----- liste et accueil
  function home(){
    const k=data.kicad,ready=k.installe;
    $("pcb-kicad-state").textContent=ready?"Installé":"Absent";$("pcb-kicad-state").className="pill"+(ready?"":" off");
    $("pcb-kicad-text").textContent=ready?"Version "+k.version+". "+(k.traceur?"Le traceur de pistes est prêt aussi.":"Le traceur de pistes ("+k.traceur_mo+" Mo) sera téléchargé à la première carte."):
      k.possible?"KiCad est le logiciel gratuit qui dessine et contrôle les cartes. Téléchargement : 1 Go. Place prise : 10 Go. Sans lui, tu peux déjà préparer et corriger un circuit.":"Installe KiCad 9 ou plus avec le gestionnaire de paquets de ton système, puis rouvre l'atelier.";
    show("pcb-install",!ready&&k.possible);shop();
    if(!$("pcb-model").options.length){$("pcb-model").append(...data.modeles.map(m=>{const o=el("option","",m.nom);o.value=m.id;return o}))}
    model();
    $("pcb-list").replaceChildren(...(data.projets.length?data.projets.map(p=>{
      const row=el("div","note-item installed-row"),t=el("div"),h=el("div","neurolab-head");
      h.append(el("strong","",p.nom),el("span","pill"+STATE[p.etat][1],STATE[p.etat][0]));
      t.append(h,el("small","",new Date(p.modifie*1000).toLocaleString("fr-FR",{dateStyle:"short",timeStyle:"short"})));
      const b=button("Ouvrir",act(()=>enter(p.id)));b.title="Voir, corriger, simuler et fabriquer ce circuit";row.append(t,b);return row}):[el("p","hint","Aucun circuit pour l'instant. Le plus simple : ouvre un circuit modèle.")]));
  }
  function model(){$("pcb-model-text").textContent=(data.modeles.find(m=>m.id===$("pcb-model").value)||{}).description||""}
  async function load(){
    data=await api("/api/pcb");home();lock(data.job.active);
    if(data.job.active){job=data.job;if(data.job.project&&!open)await enter(data.job.project);follow()}
  }
  function lock(on){busy=on;document.querySelectorAll("#pcb-install,#pcb-create,#pcb-model-go,#pcb-save,#pcb-change-go,#pcb-simulate,#pcb-build,#pcb-delete").forEach(b=>b.disabled=on);if(open)ready()}

  // ----- circuit ouvert
  async function enter(id){fill(await api("/api/pcb/circuit?id="+encodeURIComponent(id)))}
  function leave(){if(dirty&&!confirm("Tes changements ne sont pas enregistrés. Quitter ce circuit ?"))return false;open=null;dirty=false;show("pcb-circuit",false);show("pcb-home",true);say("");return true}
  function ready(){
    const ok=data&&data.kicad.installe&&!open.problemes.length&&!busy;
    $("pcb-simulate").disabled=!ok;$("pcb-simulate").textContent=open.programme?.cartes.length?"Simuler sans programme":"Simuler";$("pcb-simulate").className=open.programme?.cartes.length?"secondary":"primary";$("pcb-build").disabled=!ok||(!!open.photo&&!open.relu);
    const why=!data.kicad.installe?"Installe d'abord KiCad, depuis « ← Mes circuits ».":open.problemes.length?"Corrige d'abord le circuit.":"";
    $("pcb-simulate").title=why||(open.programme?.cartes.length?"Calcule le circuit avec des sorties que tu choisis toi-même":"Calcule les tensions et les courants, sans rien fabriquer");
    $("pcb-build").title=why||(open.photo&&!open.relu?"Compare d'abord le circuit avec ton image, puis coche la case.":"Place les composants, trace les pistes, contrôle tout, puis prépare les fichiers");
  }
  function fill(p){
    for(const x of p.pieces||[])if(!data.pieces.some(y=>y.type===x.type))data.pieces.push(x);
    open=p;dirty=false;show("pcb-home",false);show("pcb-circuit",true);
    $("pcb-title").textContent=p.brut.nom;$("pcb-state").textContent=STATE[p.etat][0];$("pcb-state").className="pill"+STATE[p.etat][1];
    $("pcb-name").value=p.brut.nom;
    const box=$("pcb-problems");box.replaceChildren();
    if(p.brut.description)box.append(el("p","hint",p.brut.description));
    if(p.note)box.append(notes([p.note]));
    if(p.manque)box.append(notes(["Atlas n'a pas ce composant dans sa bibliothèque : "+p.manque+" Le circuit utilise ce qui s'en approche, ou s'en passe."],"bad"));
    if(p.problemes.length)box.append(notes(p.problemes,"bad"));
    if(p.remarques.length)box.append(notes(p.remarques));
    show("pcb-draft",!!p.photo);
    if(p.photo){paint($("pcb-original"),p.id,"photo.jpg",1);$("pcb-checked").checked=!!p.relu}
    danger(p);parts(p);nets(p);sheets(p);
    $("pcb-buttons").replaceChildren(...settings(p.essai,sheet));$("pcb-programme").replaceChildren(...code(sheet));
    $("pcb-sim-result").replaceChildren(...simulation(p.simulation));$("pcb-result").replaceChildren(...result(sheet));
    buying(p);
    if(p.problemes.length){$("pcb-parts-box").open=true;$("pcb-nets-box").open=true}
    ready();
  }
  function danger(p,box=$("pcb-danger"),done=fill,tell=say){
    box.replaceChildren();box.classList.toggle("hidden",!p.dangers.length);if(!p.dangers.length)return;
    box.append(...p.dangers.map(d=>el("p","",d.texte)));
    if(p.accord)box.append(el("p","","Tu as confirmé avoir lu cet avertissement."));
    else{const b=button("J'ai lu et compris le risque",async()=>{try{done(await api("/api/pcb/agree",{id:p.id,confirm:true}))}catch(e){tell(e)}},"secondary");b.type="button";b.title="Sans cet accord, Atlas ne donne pas les fichiers Gerber";box.append(b)}
  }
  const touch=()=>{dirty=true};
  function input(value,label,title){const i=el("input");i.value=value??"";i.setAttribute("aria-label",label);i.title=title;i.oninput=touch;return i}
  const remove=row=>{const b=button("×",()=>{row.remove();touch()});b.title="Retirer cette ligne";b.setAttribute("aria-label","Retirer");return b};
  function part(c){
    const row=el("div","pcb-row pcb-part"),s=el("select"),pins=el("small","hint");
    s.setAttribute("aria-label","Type");s.title="Composant de la bibliothèque d'Atlas";
    if(!data.pieces.some(p=>p.type===c.type)){const o=el("option","",c.type?"Inconnu : "+c.type:"Choisis…");o.value=c.type||"";s.append(o)}
    s.append(...data.pieces.map(p=>{const o=el("option","",p.nom+(p.kicad?" (KiCad)":""));o.value=p.type;return o}));s.value=c.type||"";
    const ref=input(c.ref,"Repère","Nom court et unique : R1, C2, U1");
    const tell=()=>{const p=data.pieces.find(x=>x.type===s.value);pins.textContent=p?(p.kicad?"Bibliothèque de KiCad, à comparer avec la notice. Empreinte "+p.empreinte.split(":").pop()+". ":"")+"Broches : "+p.broches.join(", "):"";if(p&&!ref.value){let n=1;const used=[...document.querySelectorAll("#pcb-parts .pcb-part>input:first-child")].map(i=>i.value);while(used.includes(p.lettre+n))n++;ref.value=p.lettre+n}};
    s.onchange=()=>{touch();tell()};row.append(ref,s,input(c.valeur,"Valeur","Exemple : 10k, 100n, Rouge"),remove(row),pins);pins.style.gridColumn="1/-1";tell();return row;
  }
  function parts(p){$("pcb-parts-title").textContent="Composants ("+p.brut.composants.length+")";$("pcb-parts").replaceChildren(...p.brut.composants.map(part))}
  function sheets(p){
    const rows=p.fiches||[];$("pcb-sheets-box").classList.toggle("hidden",!rows.length);
    $("pcb-sheets").replaceChildren(...rows.map(f=>{
      const d=el("details"),b=el("div","pcb-sheet");d.append(el("summary","",f.titre),b);if(f.danger)b.append(notes([f.danger],"bad"));
      b.append(el("p","",f.texte),el("p","hint","Sources : "));f.sources.forEach((s,i)=>b.lastChild.append(i?" ; ":"",outside(s.nom,s.lien)));return d}));
  }
  const outside=(text,url)=>{const a=el("a","",text);a.href=url;a.target="_blank";a.rel="noopener noreferrer";return a};
  // ----- catalogue du commerce
  const dollars=v=>v==null?"prix inconnu":v.toLocaleString("fr-FR",{minimumFractionDigits:2,maximumFractionDigits:v<1?4:2})+" $";
  function shop(){
    const c=data.catalogue;$("pcb-shop-state").textContent=c.pret?"Prêt":"Absent";$("pcb-shop-state").className="pill"+(c.pret?"":" off");
    $("pcb-shop-text").textContent=c.pret?c.total.toLocaleString("fr-FR")+" composants en stock chez JLCPCB le "+new Date(c.date*1000).toLocaleDateString("fr-FR")+". Le stock et les prix bougent : vérifie sur leur site avant d'acheter.":
      "Facultatif : les composants que le fabricant JLCPCB a en stock, plus de 600 000, avec prix et notices. Téléchargement : "+c.mo+" Mo. Place gardée : 300 Mo."+(c.commence?" Déjà reçu : "+c.commence+" Mo.":"");
    $("pcb-shop-get").textContent=c.pret?"Mettre à jour":c.commence?"Continuer le téléchargement":"Télécharger le catalogue";show("pcb-shop-form",c.pret);show("pcb-shop-delete",c.pret||c.commence>0);
    if(!c.pret){$("pcb-shop-found").replaceChildren();show("pcb-shop-found-state",false)}
  }
  function offer(r,take){
    const row=el("div","note-item installed-row"),t=el("div"),links=el("small");
    t.append(el("strong","",r.nom),el("small","",[r.code,r.marque,"boîtier "+(r.boitier||"inconnu"),dollars(r.prix),r.stock.toLocaleString("fr-FR")+" en stock"].filter(Boolean).join(" · ")));
    if(r.va===false)t.append(el("small","pcb-differs","Ce boîtier ne va pas sur ta carte."));
    if(r.texte)t.append(el("small","",r.texte));
    links.append(outside("Voir chez JLCPCB",r.lien));if(r.notice)links.append(" · ",outside("Lire la notice",r.notice));t.append(links);row.append(t);
    if(take){const b=button("Prendre",take,"secondary");b.type="button";b.title="Garde cette référence pour cette ligne";row.append(b)}
    return row;
  }
  async function look(box,state,q,print="",take=null){
    const tell=t=>{$(state).textContent=t;show(state,!!t)};if(!q)return;
    $(box).replaceChildren();tell("Recherche…");
    try{
      const r=(await api("/api/pcb/catalogue?q="+encodeURIComponent(q)+"&empreinte="+encodeURIComponent(print))).resultats;
      tell(r.length?"":"Rien en stock pour cette recherche. Essaie la référence exacte, ou moins de mots.");$(box).append(...r.map(x=>offer(x,take&&(()=>take(x)))));
    }catch(e){tell(e.message)}
  }
  let choosing=null;
  const pick=(cle,code)=>act(async()=>{fill(await api("/api/pcb/buy",{id:open.id,choix:{[cle]:code}}))})();
  function buying(p){
    const c=data.catalogue,rows=p.achats;choosing=null;show("pcb-choose",false);show("pcb-choose-state",false);$("pcb-choices").replaceChildren();
    $("pcb-bom").replaceChildren(...(rows.length?rows.map(a=>{
      const row=el("div","note-item installed-row"),t=el("div"),s=el("small");t.append(el("strong","",a.nombre+" × "+a.nom+(a.valeur&&!a.nom.includes(a.valeur)?" "+a.valeur:"")),el("small","",a.refs.join(", ")),s);row.append(t);
      if(a.achat){s.append(outside(a.achat.code+" · "+a.achat.nom,a.achat.lien)," · "+dollars(a.achat.prix)+" pièce · "+a.achat.stock.toLocaleString("fr-FR")+" en stock");
        if(a.achat.va!==true)t.append(el("small",a.achat.va===false?"pcb-differs":"",a.achat.va===false?"Ce boîtier ne va pas sur ta carte.":"Compare ses dimensions avec l'empreinte "+a.empreinte+"."))}
      if(c.pret&&a.chercher){
        const b=button(a.achat?"Changer":"Choisir",()=>{choosing=a;show("pcb-choose",true);$("pcb-choose-for").textContent="Pour "+a.refs.join(", ")+" (empreinte "+a.empreinte+")";$("pcb-choose-text").value=a.chercher;$("pcb-choose").requestSubmit();$("pcb-choose-text").focus()},"secondary");
        b.type="button";b.title="Cherche une pièce en stock pour cette ligne";const acts=el("div","pcb-acts");acts.append(b);row.append(acts);
        if(a.achat){const x=button("×",()=>pick(a.cle,""));x.type="button";x.title="Enlever cette référence";x.setAttribute("aria-label","Enlever cette référence");acts.append(x)}
      }
      return row}):[el("p","hint","La liste apparaît quand le circuit est correct.")]));
    const priced=rows.filter(a=>a.achat&&a.achat.prix!=null),total=priced.reduce((n,a)=>n+a.achat.prix*a.nombre,0),left=rows.filter(a=>!a.achat).length;
    $("pcb-total").textContent=!rows.length?"":!c.pret&&!priced.length?"Pour voir des prix et des références en stock, télécharge le « Catalogue du commerce » dans « ← Mes circuits ».":
      priced.length?"Environ "+dollars(total)+" de composants pour une carte, au prix du catalogue, sans la livraison ni le montage."+(left?" "+left+" ligne"+(left>1?"s":"")+" sans référence.":""):"";
    show("pcb-total",!!$("pcb-total").textContent);show("pcb-propose",c.pret&&rows.some(a=>!a.achat&&a.chercher));
  }
  async function find(){
    const q=$("pcb-find-text").value.trim(),state=t=>{$("pcb-find-state").textContent=t;show("pcb-find-state",!!t)};if(!q)return;
    if(!data.kicad.installe){state("Installe d'abord KiCad, depuis « ← Mes circuits » : ses bibliothèques viennent avec lui.");return}
    $("pcb-found").replaceChildren();state("Recherche… La première fois, Atlas lit les bibliothèques de KiCad : quelques secondes.");
    try{
      const r=await api("/api/pcb/composants?q="+encodeURIComponent(q));
      state(r.resultats.length?"Choisi parmi "+r.total.toLocaleString("fr-FR")+" composants. Atlas ne connaît pas leurs limites : garde la notice ouverte.":"Rien ne correspond parmi "+r.total.toLocaleString("fr-FR")+" composants. Essaie la référence écrite sur la pièce, ou un mot plus simple.");
      $("pcb-found").append(...r.resultats.map(found));
    }catch(e){state(e.message)}
  }
  function found(c){
    const row=el("div","note-item installed-row"),t=el("div"),about=el("small","",[c.famille,c.broches+" broches",c.texte].filter(Boolean).join(" · "));
    t.append(el("strong","",c.nom),about);if(c.notice){const l=el("small");l.append(outside("Lire la notice",c.notice));t.append(l)}
    const add=button("Ajouter",async()=>{
      add.disabled=true;
      try{
        let p=await api("/api/pcb/composant?type="+encodeURIComponent(c.type));
        if(p.empreintes.length>1&&!row.querySelector("select")){
          const l=el("label","pcb-setting"),s=el("select");l.append(el("span","","Boîtier (empreinte)"),s);s.title="La première est celle que KiCad conseille. Prends le boîtier que tu achètes";
          s.append(...p.empreintes.map(e=>{const o=el("option","",e.split(":")[1]);o.value=e;return o}));t.append(l);add.textContent="Poser";return;
        }
        const s=row.querySelector("select");if(s&&s.selectedIndex)p=await api("/api/pcb/composant?type="+encodeURIComponent(c.type+":"+s.value));
        if(!data.pieces.some(x=>x.type===p.type))data.pieces.push(p);
        const line=part({type:p.type,valeur:p.valeur});$("pcb-parts").append(line);touch();line.scrollIntoView({block:"nearest"});$("pcb-find-state").textContent=p.nom+" est ajouté. Relie maintenant ses broches dans « Fils ».";
      }catch(e){$("pcb-find-state").textContent=e.message}finally{add.disabled=false}
    },"secondary");
    add.type="button";add.title="Ajoute ce composant au circuit";row.append(t,add);return row;
  }
  function net(name,ends,v,a){
    const row=el("div","pcb-row pcb-net");
    row.append(input(name,"Nom du fil","GND est la masse. Une tension s'écrit 5V, 3V3, 12V"),input(ends.join(", "),"Broches reliées","Exemple : R1.1, U1.VCC"),input(v,"Tension en volts","Tension fournie sur ce fil, si le nom ne la donne pas"),input(a,"Courant en ampères","Sert à choisir la largeur de la piste"),remove(row));return row;
  }
  function nets(p){
    const list=Object.entries(p.brut.liaisons),head=el("div","pcb-row pcb-net pcb-head");head.append(...["Nom","Broches reliées","Volts","Ampères",""].map(t=>el("span","",t)));
    $("pcb-nets-title").textContent="Fils ("+list.length+")";$("pcb-nets").replaceChildren(head,...list.map(([n,e])=>net(n,e,p.brut.tensions?.[n],p.brut.courants?.[n])));
  }
  function typed(){
    const out={id:open.id,nom:$("pcb-name").value,description:open.brut.description,composants:[],liaisons:{},tensions:{},courants:{},relu:!!open.photo&&$("pcb-checked").checked};
    for(const r of document.querySelectorAll("#pcb-parts .pcb-part")){const [ref,value]=r.querySelectorAll("input");out.composants.push({ref:ref.value.trim(),type:r.querySelector("select").value,valeur:value.value.trim()})}
    for(const r of document.querySelectorAll("#pcb-nets .pcb-net:not(.pcb-head)")){
      const [n,e,v,a]=[...r.querySelectorAll("input")].map(i=>i.value.trim());if(!n&&!e)continue;
      if(!n)throw Error("Un fil n'a pas de nom.");if(out.liaisons[n])throw Error("Deux fils s'appellent « "+n+" » : réunis-les sur une seule ligne.");
      out.liaisons[n]=e.split(/[,;\s]+/).filter(Boolean);if(v)out.tensions[n]=v;if(a)out.courants[n]=a;
    }
    return out;
  }
  async function save(){fill(await api("/api/pcb/save",typed()))}
  async function start(path,body){if(dirty){await save();if(open.problemes.length)throw Error("Corrige d'abord le circuit.")}await api("/api/pcb/"+path,{id:open.id,...body});follow()}

  // L'atelier et la discussion montrent le même circuit : ce qui suit reçoit { p, say, run, refresh } et ne sait pas où il est affiché.
  const sheet={get p(){return open},say,run:(path,body)=>start(path,body),refresh:async()=>enter(open.id)};

  // ----- simulation
  function settings(list,on){
    if(!list?.length)return [];
    const ran=on.p?.simulation?.programme,values=()=>({...Object.fromEntries(list.map(c=>[c.id,c.valeur])),...Object.fromEntries(fields.map(([id,i])=>[id,i.value]))}),fields=[];
    const go=()=>(ran?tryCode(on,values()):on.run("simulate",{reglages:values()})).catch(on.say);
    return list.filter(c=>!ran||c.genre!=="broche"||!ran[c.id.split(".")[0]]&&ran[c.id.split(".")[0]]!=="").map(c=>{                 // le programme commande lui-même ses sorties
      const l=el("label","pcb-setting"),i=el(c.choix?"select":"input");l.append(el("span","",c.texte+(c.unite?" ("+c.unite+")":"")),i);
      if(c.choix)i.append(...c.choix.map(o=>{const x=el("option","",o.t);x.value=o.v;return x}));else{i.type="number";i.min=c.min;i.max=c.max;i.step="any"}
      i.value=c.valeur;i.title="Change l'essai et refait le calcul";i.dataset.essai=c.id;i.onchange=go;fields.push([c.id,i]);return l});
  }
  // ----- v0.52.0 : programme de la carte. La puce est imitée dans la page, le circuit est calculé par Atlas, et ils se répondent.
  const drafts=new Map(),told=new Map();let chip=null,turn=0,trying=false;
  function puce(body){
    chip??=new Worker("/puce.js");const id=++turn;
    return new Promise((ok,no)=>{
      const late=setTimeout(()=>{chip.terminate();chip=null;no(Error("Ce programme demande trop de calcul : l'essai est arrêté."))},240000),hear=e=>{if(e.data.id!==id)return;clearTimeout(late);chip.removeEventListener("message",hear);e.data.erreur?no(Error("La puce imitée s'est arrêtée. ("+e.data.erreur+")")):ok(e.data)};
      chip.addEventListener("message",hear);chip.onerror=()=>{clearTimeout(late);chip=null;no(Error("La puce imitée n'a pas pu démarrer."))};chip.postMessage({...body,id});
    });
  }
  // L'ESP32 imité pèse 2 Mo : chargé à la première demande, et remis à la puce, qui n'a aucun accès au réseau.
  let parts32=null;
  const engine32=()=>parts32??=Promise.all(["esp32emu.wasm","esp32.rom"].map(async f=>{const r=await fetch("/vendor/esp32emu/"+f);if(!r.ok)throw Error("L'ESP32 imité manque dans Atlas : réinstalle la dernière version.");return r.arrayBuffer()})).then(([moteur,demarrage32])=>({moteur,demarrage32})).catch(e=>{parts32=null;throw e});
  const same=(a,b)=>Object.keys(a).length===Object.keys(b).length&&Object.entries(a).every(([ref,x])=>{
    const y=b[ref];return y&&x.rappels.join()===y.rappels.join()&&Object.keys(x.sorties).join()===Object.keys(y.sorties).join()&&Object.entries(x.sorties).every(([n,rows])=>rows.length===y.sorties[n].length&&rows.every((r,i)=>Math.abs(r[0]-y.sorties[n][i][0])<.02&&Math.abs(r[1]-y.sorties[n][i][1])<.05))});
  async function tryCode(on,reglages){
    if(trying)return;trying=true;const id=on.p.id,refs=on.p.programme.cartes.map(c=>c.ref),tell=t=>{told.set(id,t);document.querySelectorAll('.pcb-code-state[data-id="'+id+'"]').forEach(x=>{x.textContent=t})};
    try{
      const hex={};
      for(const c of on.p.programme.cartes){
        const draft=drafts.get(id+c.ref);if(draft!=null&&draft!==c.code)await api("/api/pcb/code",{id,ref:c.ref,code:draft});
        tell("Traduction du programme de "+c.nom+"…");const r=await api("/api/pcb/compile",{id,ref:c.ref});
        if(r.erreurs)throw Error("Programme à corriger. "+r.erreurs.join(" "));hex[c.ref]=r.flash32?{...r,...await engine32()}:r;
      }
      tell("Calcul du circuit…");
      let puces=Object.fromEntries(refs.map(r=>[r,null])),stable=false,serie={},world=await api("/api/pcb/trial",{id,reglages,puces});
      for(let n=1;n<=4&&!stable;n++){
        tell("Le programme tourne avec le circuit ("+n+")…"+(refs.some(r=>hex[r].flash32)?" Un ESP32 demande quelques secondes, ou deux minutes si son programme tourne sans pause.":refs.some(r=>hex[r].bin)?" Un Pico demande jusqu'à une minute.":""));const next={};
        for(const r of refs){const x=await puce({...hex[r],duree:world.duree,entrees:world.entrees[r],volts:world.volts[r]});next[r]={sorties:x.sorties,rappels:x.rappels};serie[r]=x.serie}
        stable=n>1&&same(puces,next);puces=next;if(!stable)world=await api("/api/pcb/trial",{id,reglages,puces});
      }
      await api("/api/pcb/trial",{id,reglages,puces,fini:true,stable,serie});for(const r of refs)drafts.delete(id+r);tell("");await on.refresh();
    }catch(e){tell(e.message);if(/Réinstalle-les/.test(e.message))await on.refresh().catch(()=>{})}finally{trying=false}
  }
  function code(on){
    const p=on.p,g=p.programme;if(!g)return [];
    const box=el("details","pcb-code"),out=[];box.open=drafts.has(p.id+"ouvert");box.ontoggle=()=>box.open?drafts.set(p.id+"ouvert",1):drafts.delete(p.id+"ouvert");
    if(!g.cartes.length)return g.autres.length?[el("p","hint","Atlas n'exécute pas encore le programme de "+g.autres.join(", ")+" : choisis toi-même ce que fait chaque sortie. L'Arduino Uno, le Nano, l'ATmega328P, le Raspberry Pi Pico et l'ESP32 (WROOM-32) sont prêts.")]:[];
    const go=(label,title,fn,cls="secondary")=>{const b=button(label,()=>Promise.resolve(fn()).catch(on.say),cls);b.type="button";b.title=title;b.dataset.go="1";b.disabled=job.active;return b};
    const heading=el("summary","","Programme de la carte");box.append(heading);
    for(const c of g.cartes){
      const l=el("label","field"),t=el("textarea","pcb-source"),key=p.id+c.ref;l.append(el("span","","Programme de "+c.nom+(c.depart?" (écrit par Atlas pour ce circuit, à changer)":"")),t);
      t.value=drafts.get(key)??c.code;t.rows=14;t.spellcheck=false;t.maxLength=60000;t.title="Le programme Arduino. Atlas le garde avec ce circuit";t.oninput=()=>drafts.set(key,t.value);
      t.onkeydown=e=>{if(e.key==="Tab"&&!e.shiftKey&&t.selectionStart!==t.selectionEnd){e.preventDefault();t.setRangeText("  ",t.selectionStart,t.selectionStart,"end")}};
      const wires=el("p","hint",c.broches.length?"Broches : "+c.broches.map(b=>b.broche+" ("+b.fil+")").join(", ")+".":"Aucune broche de cette carte n'est reliée.");
      const f=el("form","pcb-line"),q=el("label","field"),i=el("input"),b=el("button","secondary","Demander à l'IA");q.append("Ce que le programme doit faire",i);i.maxLength=2000;i.placeholder="Exemple : la LED s'allume quand il fait sombre";i.title="Ton IA locale écrit le programme, et Atlas vérifie qu'il se traduit";
      b.title="Remplace le programme ci-dessus";b.dataset.go="1";b.disabled=job.active;f.append(q,b);
      f.onsubmit=async e=>{e.preventDefault();try{if(drafts.has(key))await api("/api/pcb/code",{id:p.id,ref:c.ref,code:t.value});drafts.delete(key);drafts.set(p.id+"ouvert",1);await on.run("code_ia",{ref:c.ref,texte:i.value})}catch(x){on.say(x)}};
      box.append(wires,l,f);
    }
    const bar=el("div","button-row"),state=el("p","hint pcb-code-state",told.get(p.id)||"");state.dataset.id=p.id;state.setAttribute("role","status");
    if(!g.pret)bar.append(...g.outils.map(o=>go("Installer "+o.nom,"Télécharge les outils officiels d'Arduino pour cette carte, une seule fois",async()=>{if(!confirm("Télécharger "+o.nom+" ("+o.mo+" Mo) ? Ils prennent "+o.disque+" Mo sur le disque."))return;drafts.set(p.id+"ouvert",1);await on.run("arduino_install",{confirm:true,famille:o.famille})},"primary")));
    else bar.append(go("Essayer le programme","Traduit le programme, l'exécute et simule le circuit avec lui",()=>tryCode(on),"primary"));
    for(const c of g.cartes)bar.append(go("Enregistrer en .ino"+(g.cartes.length>1?" ("+c.ref+")":""),"Pour l'ouvrir dans le logiciel Arduino et l'envoyer à ta vraie carte",()=>downloadBlob("programme-"+c.ref.toLowerCase()+".ino",new Blob([drafts.get(p.id+c.ref)??c.code]))),
      ...(c.depart&&!drafts.has(p.id+c.ref)?[]:[go("Programme de départ","Remet le programme simple écrit par Atlas",async()=>{if(!confirm("Remplacer ton programme par celui de départ ?"))return;await api("/api/pcb/code",{id:p.id,ref:c.ref,code:""});drafts.delete(p.id+c.ref);await on.refresh()})]));
    box.append(bar,state);out.push(box);return out;
  }
  const GLOW={rouge:"#ff3b30",red:"#ff3b30",verte:"#1fc45a",vert:"#1fc45a",green:"#1fc45a",bleue:"#3b8bff",bleu:"#3b8bff",blue:"#3b8bff",jaune:"#ffc400",yellow:"#ffc400",orange:"#ff8a00",blanche:"#cfe6ff",blanc:"#cfe6ff",white:"#cfe6ff"};
  const calm=matchMedia("(prefers-reduced-motion: reduce)");
  /** Le circuit en marche : une tuile par chose qui s'allume, tourne, colle, ou sur laquelle on appuie. */
  function film(s){
    const rows=s.vivant||[];if(!rows.length)return [];
    const box=el("div","pcb-film"),stage=el("div","pcb-stage"),last=rows[0].serie.length-1,beat=Math.max(0,...Object.values(s.frequences||{}));
    const slow=Math.max(1,4/s.duree,Math.min(20,beat/2.5)),length=Math.min(40,s.duree*slow);      // jamais plus de 2 à 3 éclats par seconde à l'écran
    const tiles=rows.map(r=>{
      const t=el("div","pcb-tile"),svg=svgEl("svg",{viewBox:"0 0 48 48","aria-hidden":"true"}),state=el("small"),add=(tag,a)=>{const n=svgEl(tag,a);svg.append(n);return n};let set;
      const line={fill:"none",stroke:"currentColor","stroke-width":2.5,"stroke-linecap":"round"};
      if(r.genre==="led"){
        const word=(r.valeur||"").toLowerCase().split(/\s+/).find(w=>GLOW[w]),color=GLOW[word]||"#ff3b30",halo=add("circle",{cx:24,cy:24,r:22,fill:color}),lens=add("circle",{cx:24,cy:24,r:12,fill:color,stroke:"currentColor","stroke-width":2});
        set=v=>{const b=Math.min(1,Math.sqrt(v));halo.setAttribute("fill-opacity",(b*.38).toFixed(2));lens.setAttribute("fill-opacity",(.12+b*.88).toFixed(2));return v>.05?"allumée":"éteinte"};
      }else if(r.genre==="moteur"){
        add("circle",{cx:24,cy:24,r:19,...line});const fan=add("path",{d:"M24 24V9M24 24l13 8M24 24l-13 8",...line,"stroke-width":4});let turn=0;
        set=(v,k,was)=>{turn=(turn+Math.max(0,k-was)*v*14)%360;fan.setAttribute("transform","rotate("+turn.toFixed(0)+" 24 24)");return v>.5?"tourne":"arrêté"};
      }else if(r.genre==="relais"||r.genre==="interrupteur"){
        add("path",{d:"M4 34h10M34 34h10M34 14h10",...line});add("circle",{cx:14,cy:34,r:2.5,fill:"currentColor"});const arm=add("path",line);
        set=v=>{arm.setAttribute("d",v>.5?"M14 34L34 15":"M14 34H34");return r.genre==="relais"?(v>.5?"collé":"au repos"):"position "+(v>.5?"C":"A")};
      }else if(r.genre==="buzzer"){
        add("path",{d:"M8 19h8l10-8v26l-10-8H8z",...line,"stroke-linejoin":"round"});const waves=add("path",{d:"M32 18q4 6 0 12M38 13q8 11 0 22",...line});
        set=v=>{waves.setAttribute("stroke-opacity",v>.3?1:.08);return v>.3?"sonne":"muet"};
      }else if(r.genre==="lumiere"){
        const sky=add("circle",{cx:24,cy:24,r:12,fill:"#f5b301",stroke:"currentColor","stroke-width":2}),rays=add("path",{d:"M24 3v5M24 40v5M3 24h5M40 24h5M9 9l4 4M35 35l4 4M39 9l-4 4M13 35l-4 4",...line});
        set=v=>{const b=Math.min(1,Math.max(0,(Math.log10(Math.max(v,.1))+1)/5));sky.setAttribute("fill-opacity",b.toFixed(2));rays.setAttribute("stroke-opacity",b.toFixed(2));return v<30?"sombre":v<2000?"pièce éclairée":"plein jour"};
      }else if(r.genre==="temperature"){
        add("path",{d:"M20 28V9a4 4 0 0 1 8 0v19a8 8 0 1 1-8 0z",...line});const mercury=add("path",{stroke:"#d6453d","stroke-width":4,"stroke-linecap":"round"});add("circle",{cx:24,cy:34,r:4.5,fill:"#d6453d"});
        set=v=>{mercury.setAttribute("d","M24 34V"+(28-v/50*18).toFixed(1));return Math.round(v)+" °C"};
      }else if(r.genre==="bouton"){
        add("path",{d:"M6 36h36",...line});const cap=add("rect",{x:13,width:22,rx:4,fill:"var(--accent)"});
        set=v=>{cap.setAttribute("y",v>.5?27:17);cap.setAttribute("height",v>.5?7:17);return v>.5?"appuyé":"relâché"};
      }else if(r.genre==="charge"){
        const lamp=add("rect",{x:9,y:12,width:30,height:24,rx:5,fill:"#1fc45a",stroke:"currentColor","stroke-width":2});
        set=v=>{lamp.setAttribute("fill-opacity",Math.min(1,v).toFixed(2));return v>.5?"alimenté":"coupé"};
      }else{
        const bit=add("text",{x:24,y:33,"text-anchor":"middle","font-size":26,"font-weight":700,fill:"currentColor"}),ring=add("circle",{cx:24,cy:24,r:20,...line});
        set=v=>{bit.textContent=v>.5?"1":"0";ring.setAttribute("stroke",v>.5?"var(--accent)":"currentColor");ring.setAttribute("stroke-opacity",v>.5?1:.35);return v>.5?"à 1":"à 0"};
      }
      const name=r.genre==="broche"||r.genre==="signal"?r.ref.split(".").pop():r.ref;
      t.append(svg,el("strong","",name),state);t.title=r.ref+(r.valeur?" · "+r.valeur:"");stage.append(t);
      return (k,was)=>{state.textContent=set(r.serie[k],k,was)};
    });
    const bar=el("div","pcb-play"),range=el("input"),when=el("small"),go=iconButton("play","Lecture",()=>play(!on),"secondary");go.type="button";
    range.type="range";range.min=0;range.max=last;range.value=0;range.setAttribute("aria-label","Moment de l'essai");range.title="Glisse pour choisir un moment de l'essai";
    let on=false,frame=0,from=0,now=0;
    const clock=t=>s.duree>=1?t.toLocaleString("fr-FR",{minimumFractionDigits:1,maximumFractionDigits:1})+" s":seconds(t);
    const draw=k=>{tiles.forEach(f=>f(k,now));now=k;range.value=k;when.textContent=clock(k/last*s.duree)+" sur "+clock(s.duree)+(slow>1.05?" · ralenti "+Math.round(slow)+" fois":"")};
    const step=t=>{if(!on||!box.isConnected){on=false;return}if(!from)from=t-now/last*length*1000;let k=Math.floor((t-from)/1000/length*last);if(k>last){from=t;now=0;k=0}if(k!==now)draw(k);frame=requestAnimationFrame(step)};
    const play=want=>{on=want;from=0;cancelAnimationFrame(frame);go.replaceChildren(icon(on?"pause":"play"),document.createTextNode(on?"Pause":"Lecture"));go.title=on?"Arrêter l'image":"Voir le circuit fonctionner";if(on)frame=requestAnimationFrame(step)};
    range.oninput=()=>{play(false);draw(Number(range.value))};draw(0);bar.append(go,range,when);box.append(stage,bar);play(false);
    if(!calm.matches){let first=true;const see=new IntersectionObserver(e=>{const v=e.some(x=>x.isIntersecting);if(v&&first){first=false;play(true)}else if(!v&&on){play(false);first=true}if(!box.isConnected&&!first)see.disconnect()});see.observe(box)}
    return [box];
  }
  /** v0.71.0 : le même essai avec des pièces décalées dans leurs tolérances. */
  function real(r){
    const often=n=>n===r.essais?"à chaque fois":n+" fois sur "+r.essais,rows=[...r.change,...r.alertes].map(x=>x.texte+" ("+often(x.fois)+")"),beat=Object.entries(r.rythmes)[0],out=el("div","pcb-real");
    out.append(el("h4","","Avec des pièces comme en vrai"),el("p","hint",r.pareils===r.essais?"Même résultat aux "+r.essais+" essais, avec des pièces dans leurs tolérances, une alimentation à 5 % près et de 5 à 45 °C.":r.pareils?"Même résultat à "+r.pareils+" essais sur "+r.essais+". Voici ce qui change parfois :":"Le résultat change à chaque essai. Voici ce qui arrive :"));
    if(rows.length)out.append(notes(rows,r.alertes.length?"bad":""));
    if(beat)out.append(el("p","hint","Le rythme varie entre "+beat[1].map(f=>fmtNum(f)).join(" et ")+" fois par seconde selon les pièces."));
    return [out];
  }
  function simulation(s){
    const box=el("div");if(!s)return [];
    if(s.resume.length)box.append(notes(s.resume,"told"));
    if(s.alertes.length)box.append(notes(s.alertes,"bad"));else box.append(el("p","hint","Aucun composant simulé n'est en surcharge."));
    box.append(...film(s));if(s.reel)box.append(...real(s.reel));if(s.conseils.length)box.append(notes(s.conseils));
    const names=Object.keys(s.courbes);if(names.length){const d=el("details");d.append(el("summary","","Courbes"),...chart(s,names));box.append(d)}
    const facts=[...Object.entries(s.alimentations).map(([n,a])=>n+" ("+volts(a.volts)+") : "+amps(a.moyen)+" en moyenne, "+amps(a.max)+" au plus."),
      ...s.composants.map(c=>c.ref+" : "+c.texte+"."),...s.notes];
    const d=el("details");d.append(el("summary","","Tensions et courants"),table(["Fil","À la fin","Minimum","Maximum"],s.tensions.map(t=>[t.nom,volts(t.fin),volts(t.min),volts(t.max)])),notes(facts));box.append(d);
    for(const [ref,text] of Object.entries(s.programme||{})){const c=el("details");c.open=!!text;c.append(el("summary","","Console série de "+ref),text?el("pre","pcb-serial",text.split(/\r?\n/).slice(0,200).join("\n")):el("p","hint","Le programme n'a rien écrit avec Serial."));box.append(c)}
    if(s.programme)box.append(el("p","hint","Le vrai programme a été exécuté pendant "+seconds(s.duree)+"."));
    if(s.ignores.length)box.append(el("p","hint","Pas simulé : "+s.ignores.join(", ")+"."));
    return [...box.childNodes];
  }
  function chart(s,names){
    const W=720,H=260,L=46,R=10,T=10,B=28,time=s.temps,end=time[time.length-1]||1,all=names.flatMap(n=>s.courbes[n]);
    const ticks=niceTicks(Math.min(...all)>-0.3?0:Math.min(...all),Math.max(0.1,...all)),lo=ticks[0],hi=ticks[ticks.length-1],X=t=>L+t/end*(W-L-R),Y=v=>T+(hi-Math.max(lo,v))/(hi-lo)*(H-T-B);
    const svg=svgEl("svg",{viewBox:`0 0 ${W} ${H}`,class:"pcb-chart",role:"img","aria-label":"Tensions pendant "+seconds(end)+" : "+names.join(", ")});
    for(const t of ticks)svg.append(svgEl("line",{x1:L,x2:W-R,y1:Y(t),y2:Y(t),stroke:"currentColor","stroke-opacity":t===0?.35:.12}),svgEl("text",{x:L-6,y:Y(t)+4,"text-anchor":"end"},fmtNum(t)+" V"));
    for(let i=0;i<=4;i++)svg.append(svgEl("text",{x:X(end*i/4),y:H-8,"text-anchor":i===0?"start":i===4?"end":"middle"},seconds(end*i/4)));
    names.forEach((n,i)=>svg.append(svgEl("polyline",{points:s.courbes[n].map((v,k)=>X(time[k]).toFixed(1)+","+Y(v).toFixed(1)).join(" "),fill:"none",stroke:COLORS[i%COLORS.length],"stroke-width":2,"stroke-linejoin":"round"})));
    const line=svgEl("line",{y1:T,y2:H-B,stroke:"currentColor","stroke-opacity":.4,visibility:"hidden"});svg.append(line);
    const legend=el("div","pcb-legend"),labels=names.map((n,i)=>{const x=el("span"),c=el("i"),t=el("span","",n);c.style.background=COLORS[i%COLORS.length];x.append(c,t);legend.append(x);return t});const when=el("span","","");legend.append(when);
    const at=e=>{const b=svg.getBoundingClientRect(),t=((e.clientX-b.left)/b.width*W-L)/(W-L-R)*end;if(t<0||t>end)return;let k=time.findIndex(x=>x>=t);if(k<0)k=time.length-1;
      line.setAttribute("x1",X(time[k]));line.setAttribute("x2",X(time[k]));line.setAttribute("visibility","visible");names.forEach((n,i)=>{labels[i].textContent=n+" : "+volts(s.courbes[n][k])});when.textContent="à "+seconds(time[k])};
    svg.addEventListener("pointermove",at);svg.addEventListener("pointerdown",at);
    svg.addEventListener("pointerleave",()=>{line.setAttribute("visibility","hidden");names.forEach((n,i)=>{labels[i].textContent=n});when.textContent=""});
    return [svg,legend];
  }

  // ----- carte
  function result(on){
    const p=on.p,r=p.resultat,box=el("div"),out=()=>[...box.childNodes];if(!r)return [];
    const doing=fn=>async()=>{try{on.say("");await fn()}catch(x){on.say(x)}};
    if(r.perime)box.append(notes(["Le circuit a changé depuis : ces images montrent l'ancienne carte. Fabrique-la de nouveau."],"bad"));
    const c=r.carte;box.append(el("p","hint",(r.erreurs?"KiCad a trouvé "+r.erreurs+" erreur(s) : pas de fichier Gerber.":"KiCad n'a trouvé aucune erreur.")+" Carte de "+c.largeur+" × "+c.hauteur+" mm, 2 faces, "+c.pistes+" segments de piste, "+c.vias+" trous de liaison."));
    const bad=r.alertes.filter(a=>a.niveau==="erreur").map(a=>a.texte),soft=r.alertes.filter(a=>a.niveau!=="erreur").map(a=>a.texte);
    if(bad.length)box.append(notes(bad,"bad"));if(soft.length)box.append(notes(soft));
    if(r.images.length){
      if(!r.images.includes(shown))shown=r.images[0];
      const tabs=el("div","pcb-tabs"),img=el("img","pcb-picture"),set=n=>{shown=n;paint(img,p.id,n,r.date);img.alt=PICTURES[n]+" de « "+p.brut.nom+" »";[...tabs.children].forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.n===n)))};
      tabs.append(...r.images.map(n=>{const b=button(PICTURES[n],()=>set(n));b.type="button";b.dataset.n=n;return b}));
      img.title="Clique pour agrandir";img.onclick=()=>img.classList.toggle("big");set(shown);box.append(tabs,img);
    }
    if(r.pistes.length)box.append(el("p","hint","Largeur des pistes d'alimentation : "+r.pistes.map(p=>p.nom+" "+p.largeur.toLocaleString("fr-FR")+" mm pour "+amps(p.courant)).join(", ")+"."));
    if(r.perime)return out();
    if(p.problemes.length){box.append(notes(["Atlas ne donne pas les fichiers de cette carte : corrige d'abord ce qui est écrit en rouge. Si tu as déjà téléchargé ses fichiers Gerber, ne la commande pas."],"bad"));return out()}
    if(!r.erreurs&&p.dangers.length&&!p.accord)box.append(notes(["Les fichiers Gerber t'attendent : lis d'abord l'avertissement en rouge."],"bad"));
    const list=el("div","notes-list");
    for(const f of r.fichiers){
      const row=el("div","note-item"),t=el("div");t.append(el("strong","",f.texte),el("small","",f.nom+" · "+Math.max(1,Math.round(f.taille/1024)).toLocaleString("fr-FR")+" Ko"));
      const b=button("Télécharger",doing(async()=>{const x=await fetch("/api/pcb/file?id="+p.id+"&nom="+encodeURIComponent(f.nom),{headers:{"X-Local-Token":token}});if(!x.ok)throw Error("Ce fichier n'est plus disponible.");downloadBlob(f.nom,await x.blob())}));b.title="Garder une copie de ce fichier";row.append(t,b);list.append(row);
    }
    const bar=el("div","button-row"),put=(label,title,fn)=>{const b=button(label,doing(fn),"secondary");b.type="button";b.title=title;bar.append(b)};
    put("Tout enregistrer dans Documents","Copie le projet KiCad et les fichiers dans Documents, Atlas, PCB",async()=>{const x=await api("/api/pcb/export",{id:p.id});on.say("Enregistré dans "+x.dossier)});
    put("Ouvrir dans KiCad","Ouvre une copie : tes changements dans KiCad n'abîment pas le circuit d'Atlas",async()=>{const x=await api("/api/pcb/open_kicad",{id:p.id});on.say("KiCad s'ouvre. Copie : "+x.dossier)});
    box.append(list,bar);return out();
  }

  // ----- travail en cours
  async function follow(){
    if(following)return;following=true;lock(true);show("pcb-job",true);let step="";
    for(;;){
      try{job=await api("/api/pcb/job")}catch(e){job={...job,active:true,text:"Atlas ne répond pas…"}}
      $("pcb-job-text").textContent=job.text;$("pcb-bar").value=job.progress;
      const next=job.project+"/"+(job.etape||"");if(next!==step){step=next;await reload(job.project)}else progress();
      if(!job.active)break;
      await new Promise(r=>setTimeout(r,700));
    }
    following=false;show("pcb-job",false);
    const shown=$("pcb-dialog").open;
    try{data=await api("/api/pcb");home();if(job.project){if(shown&&(!open||open.id===job.project)&&!dirty)await enter(job.project);await reload(job.project,true)}}catch(e){job.text=e.message}
    lock(false);if(shown)say(job.text);
  }
  async function begin(text,image){await api("/api/pcb/create",{texte:text,image});follow()}

  $("pcb-open").onclick=()=>launch();
  async function launch(){if(!$("pcb-dialog").open)$("pcb-dialog").showModal();try{await load()}catch(e){say(e)}}
  $("pcb-dialog").addEventListener("cancel",e=>{if(open&&dirty&&!leave())e.preventDefault()});
  $("pcb-back").onclick=act(async()=>{if(leave())await load()});
  $("pcb-model").onchange=model;
  $("pcb-install").onclick=act(async()=>{if(!confirm("Télécharger KiCad (1 Go) et l'installer sur ce PC ? Il faut 10 Go libres. Windows te demandera l'autorisation."))return;await api("/api/pcb/install",{confirm:true});follow()});
  $("pcb-photo").onclick=()=>$("pcb-photo-file").click();
  $("pcb-photo-file").onchange=()=>{photo=$("pcb-photo-file").files[0]||null;$("pcb-photo-name").textContent=photo?photo.name:"";$("pcb-photo-file").value=""};
  $("pcb-form").addEventListener("submit",act(async()=>{
    let image="";if(photo)image=(await api("/api/files/upload",{name:photo.name,data:await base64File(photo)})).id;
    await begin($("pcb-idea").value,image);photo=null;$("pcb-photo-name").textContent="";
  }));
  $("pcb-model-go").onclick=act(async()=>fill(await api("/api/pcb/model",{modele:$("pcb-model").value})));
  $("pcb-name").oninput=touch;$("pcb-checked").onchange=act(save);
  $("pcb-shop-get").onclick=act(async()=>{if(!confirm("Télécharger le catalogue de JLCPCB ("+data.catalogue.mo+" Mo) ? Il faut environ 2 Go libres pendant la préparation."))return;await api("/api/pcb/catalogue_install",{confirm:true});follow()});
  $("pcb-shop-delete").onclick=act(async()=>{if(!confirm("Supprimer le catalogue de ce PC ? Tes circuits restent."))return;data=await api("/api/pcb/catalogue_delete",{confirm:true});home()});
  $("pcb-shop-form").addEventListener("submit",e=>{e.preventDefault();look("pcb-shop-found","pcb-shop-found-state",$("pcb-shop-find").value.trim())});
  $("pcb-choose").addEventListener("submit",e=>{e.preventDefault();const a=choosing;if(a)look("pcb-choices","pcb-choose-state",$("pcb-choose-text").value.trim(),a.empreinte,x=>pick(a.cle,x.code))});
  $("pcb-propose").onclick=act(async()=>fill(await api("/api/pcb/propose",{id:open.id})));
  $("pcb-find").addEventListener("submit",e=>{e.preventDefault();find()});
  $("pcb-add-part").onclick=()=>{$("pcb-parts").append(part({}));touch()};$("pcb-add-net").onclick=()=>{$("pcb-nets").append(net("",[]));touch()};
  $("pcb-save").onclick=act(async()=>{await save();say(open.problemes.length?"Enregistré, mais le circuit est à corriger.":"Enregistré : le circuit est correct.")});
  $("pcb-change-form").addEventListener("submit",act(async()=>{const text=$("pcb-change").value;await start("change",{texte:text});$("pcb-change").value=""}));
  $("pcb-simulate").onclick=act(()=>start("simulate",{reglages:Object.fromEntries([...document.querySelectorAll("#pcb-buttons [data-essai]")].map(i=>[i.dataset.essai,i.value]))}));
  $("pcb-build").onclick=act(()=>start("build",{trous:$("pcb-holes").checked}));
  $("pcb-stop").onclick=act(()=>api("/api/pcb/cancel",{}));
  $("pcb-delete").onclick=act(async()=>{if(!confirm("Supprimer « "+open.brut.nom+" » et ses fichiers ? Ce que tu as enregistré dans Documents reste."))return;await api("/api/pcb/delete",{id:open.id,confirm:true});dirty=false;leave();await load()});

  // ----- proposition dans le chat
  function card(msg){
    const offer=msg.metadata.pcb_offer,box=el("div","vision-card"),head=el("div","vision-head"),bar=el("div","button-row"),note=el("p","vision-state",offer.image?"Une IA qui voit recopie ton image. Tu compares ensuite chaque ligne avec l'original.":"Ton IA locale choisit les composants et les relie. Tu relis avant de fabriquer.");
    head.append(el("strong","","Faire ce circuit dans l'Atelier PCB"),infoButton(INFOS.pcb,"l'Atelier PCB",box));
    const go=button("Préparer le circuit",async()=>{await launch();try{if(open&&!leave())return;await begin(offer.texte,offer.image)}catch(e){say(e)}},"primary");go.title="Ouvre l'Atelier PCB et lance la préparation";
    const plain=button("Répondre seulement avec des mots",()=>words(msg),"secondary");plain.title="Pose la même question à ton IA, sans l'atelier";
    bar.append(go,plain);box.append(head,note,bar);return box;
  }

  // ----- v0.51.0 : le circuit dans la discussion. La réponse montre son avancement, puis le circuit, la simulation et la carte.
  const seen=new Map(),STEPS=[["circuit","Circuit"],["simulation","Simulation"],["carte","Carte"]];
  const cards=id=>[...document.querySelectorAll(".pcb-live")].filter(b=>!id||b.dataset.id===id);
  async function reload(id,done){
    const here=cards(id);if(!id||!here.length)return progress();
    try{seen.set(id,await api("/api/pcb/circuit?id="+encodeURIComponent(id)))}catch(e){seen.set(id,{perdu:e.message})}
    if(done&&state.chat&&!state.busy)try{                                              // le texte de la réponse a été complété par Atlas
      const chat=state.chat,fresh=await api("/api/messages?id="+chat);
      if(chat===state.chat)for(const m of fresh){const old=state.messages.find(x=>x.id===m.id),row=document.querySelector('#message-list .message[data-id="'+m.id+'"]');
        if(old&&row&&m.metadata?.pcb&&old.content!==m.content){old.content=m.content;const t=row.querySelector(".message-text");t.replaceChildren();renderText(t,m.content)}}
    }catch{}
    cards(id).forEach(b=>b.draw());
  }
  function progress(){cards().forEach(b=>b.tick())}
  function live(msg){
    const id=msg.metadata.pcb.id,box=el("div","pcb-live"),text=el("p","hint pcb-said"),line=el("div","pcb-running"),name=el("strong"),bar=el("progress"),stop=button("Arrêter",()=>api("/api/pcb/cancel",{}).catch(tell),"secondary");
    const tell=e=>{const t=e&&e.message||String(e||"");text.textContent=t;text.classList.toggle("hidden",!t)};tell("");
    box.dataset.id=id;bar.max=100;bar.setAttribute("aria-label","Travail en cours");name.setAttribute("role","status");stop.type="button";stop.title="Arrête ce travail. Ce qui est déjà fait est gardé";line.append(name,bar,stop);
    const mine=()=>job.active&&job.project===id,latest=()=>{const all=state.messages.filter(m=>m.metadata?.pcb?.id===id);return !all.length||all[all.length-1]===msg||all[all.length-1].id===msg.id};
    const run=async(path,body)=>{tell("");job=await api("/api/pcb/"+path,{id,...body});box.draw();follow()};
    const go=(label,title,fn,cls="secondary")=>{const b=button(label,()=>fn().catch(tell),cls);b.type="button";b.title=title;b.disabled=job.active;b.dataset.go="1";return b};
    box.tick=()=>{const on=mine();line.classList.toggle("hidden",!on);if(on){name.textContent=job.text;bar.value=job.progress}box.querySelectorAll("[data-go]").forEach(b=>b.disabled=job.active)};
    box.draw=()=>{
      // Une carte qui grandit reste visible : en bas de la conversation, on garde son début à l'écran.
      const room=$("messages"),row=box.closest(".message"),stick=row&&row===row.parentNode?.lastChild&&nearBottom();fresh();
      if(stick){room.scrollTop=room.scrollHeight;if(row.offsetHeight>room.clientHeight-60)room.scrollTop+=row.getBoundingClientRect().top-room.getBoundingClientRect().top-12}
    };
    const fresh=()=>{
      const p=seen.get(id);if(!p){box.replaceChildren(el("p","hint","Lecture du circuit…"));return}
      if(p.perdu){box.replaceChildren(el("p","hint","Ce circuit n'est plus dans l'Atelier PCB."));return}
      if(!latest()){box.replaceChildren(el("p","hint","La suite de ce circuit est plus bas dans la conversation."));return}
      const on2={p,run,say:tell,refresh:async()=>{await reload(id)}};
      const wait=p.suite.attend,on=mine(),made=p.resultat&&!p.resultat.perime,atelier=()=>go("Ouvrir dans l'Atelier PCB","Pour corriger chaque composant et chaque fil à la main",async()=>{await launch();if(open&&open.id!==id&&!leave())return;await enter(id)});
      const head=el("div","vision-head"),steps=el("ol","pcb-steps"),done=[!p.suite.vide&&!p.problemes.length,!!p.simulation,!!made];
      const mark=on?["En cours",""]:p.suite.vide?["Pas fini"," off"]:wait==="comparer"?["À comparer"," warn"]:STATE[p.etat];
      head.append(el("strong","",p.suite.vide?"Circuit en préparation":p.brut.nom),el("span","pill"+mark[1],mark[0]),infoButton(INFOS.pcbchat,"le circuit dans la discussion",box));
      steps.append(...STEPS.map(([key,label],i)=>{const now=on&&job.etape===key,li=el("li",now?"now":done[i]?"done":"",label);li.append(el("span","sr-only",now?" : en cours":done[i]?" : fait":" : à faire"));return li}));
      const list=[head,steps,line,text];
      if(p.dangers.length){const d=el("div","pcb-alert");danger(p,d,q=>{seen.set(id,q);box.draw()},tell);list.push(d)}
      if(!p.suite.vide&&p.problemes.length)list.push(notes(p.problemes,"bad"));
      if(!on&&wait==="comparer"){const img=el("img","pcb-picture");img.alt="Ton image de départ";paint(img,id,"photo.jpg",1);list.push(img)}
      if(p.simulation){
        const part=el("section"),d=el("details");part.append(el("h4","","Simulation"),...simulation(p.simulation));
        if(p.essai.length){const g=el("div","pcb-settings");g.append(...settings(p.essai,on2));g.querySelectorAll("select,input").forEach(i=>{i.dataset.go="1";i.disabled=job.active});d.append(el("summary","","Changer l'essai : boutons, lumière, sorties"),g);part.append(d)}
        part.append(...code(on2));list.push(part);
      }
      if(p.resultat){const part=el("section");part.append(el("h4","","Schéma, carte et fichiers"),...result({p,say:tell}));list.push(part)}
      if(!p.suite.vide&&p.brut.composants.length){
        const d=el("details"),rows=Object.entries(p.brut.liaisons).map(([n,e])=>[n,e.join(", ")]);d.append(el("summary","","Composants et fils ("+p.brut.composants.length+")"));const scroll=el("div","pcb-scroll");
        scroll.append(p.achats.length?table(["Nombre","Composant","Valeur","Repères"],p.achats.map(a=>[a.nombre,a.nom,a.valeur||"–",a.refs.join(", ")])):table(["Repère","Type","Valeur"],p.brut.composants.map(c=>[c.ref,c.type,c.valeur||"–"])),table(["Fil","Broches reliées"],rows));
        d.append(scroll);d.open=!on&&wait==="comparer";list.push(d);
        if(p.remarques.length){const r=el("details");r.append(el("summary","","Remarques ("+p.remarques.length+")"),notes(p.remarques));list.push(r)}
      }
      const bar2=el("div","button-row");
      if(!on){
        if(wait==="kicad"){const k=data?.kicad;if(!k||k.possible)bar2.append(go("Installer KiCad et continuer","Télécharge KiCad (1 Go), l'installe, puis reprend ce circuit",async()=>{if(!confirm("Télécharger KiCad (1 Go) et l'installer sur ce PC ? Il faut 10 Go libres. Windows te demandera l'autorisation."))return;await run("install",{confirm:true,then:id})},"primary"));else tell("Installe KiCad 9 ou plus avec le gestionnaire de paquets de ton système, puis appuie sur « Continuer ».")}
        if(wait==="comparer")bar2.append(go("J'ai comparé, continuer","Confirme que chaque composant et chaque fil correspond à ton image",async()=>{seen.set(id,await api("/api/pcb/save",{...p.brut,id,relu:true}));await run("continue")},"primary"));
        if(wait==="reprendre"||wait==="kicad"&&data&&!data.kicad.possible)bar2.append(go("Continuer","Reprend là où le travail s'est arrêté",()=>run("continue"),"primary"));
        if(p.suite.retour)bar2.append(go("Annuler ce changement","Revient au circuit d'avant. Le même bouton rend ensuite cette version",()=>run("undo")));
      }
      if(!p.suite.vide)bar2.append(atelier());
      if(msg.metadata.pcb.quoi==="nouveau"&&state.messages[state.messages.length-1]?.id===msg.id){
        const plain=button("Répondre seulement avec des mots",async()=>{if(on)await api("/api/pcb/cancel",{}).catch(()=>{});words(msg)},"secondary");plain.type="button";plain.title="Pose la même question à ton IA, sans faire de circuit";bar2.append(plain);
      }
      list.push(bar2);box.replaceChildren(...list);box.tick();
    };
    box.draw();
    (async()=>{try{if(!data)data=await api("/api/pcb");if(!following){const j=await api("/api/pcb/job");if(!following)job=j}}catch{}await reload(id);if(job.active&&!following)follow()})();
    return box;
  }
  function words(msg){const at=state.messages.findIndex(m=>m===msg||m.id&&m.id===msg.id),asked=state.messages[at-1];if(asked?.role==="user"&&!state.busy)resendFrom(asked,stripAttach(asked.content),{pcb:false})}
  return {card,live,launch,enter};
})();
