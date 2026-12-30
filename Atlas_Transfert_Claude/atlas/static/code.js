"use strict";
// Panneau de droite : code de la discussion (v0.43.0) et aperçu HTML / SVG / Mermaid isolé (v0.9.1, iframe sandbox).
// Chargé avant app.js : à la lecture du fichier, rien ici ne dépend encore de ses outils ($, el, button, api…).

// --- Lire les blocs ``` d'une réponse. Le chat et le panneau passent par la même fonction, pour voir les mêmes blocs. ---
function readFence(lines,i){
  const open=lines[i].match(/^\s*(```+|~~~+)(.*)$/);if(!open)return null;
  const h=open[2].trim(),named=/^(fichier|file):/i.test(h),whole=named||/^(markdown|md)$/i.test(h),lang=named?h:h.split(/\s/)[0],code=[];i++;
  // Un document peut contenir du code : « ```python » y ouvre un bloc intérieur, que le « ``` » suivant referme.
  // Dans un document Markdown, « ``` » juste sous un titre ouvre aussi un bloc : on ne ferme pas un document sur un titre.
  const doc=/^(markdown|md)$|\.(md|markdown)$/i.test(h);let inner=false,last="";
  while(i<lines.length){const t=lines[i].trim();if(t.startsWith(open[1])){if(inner)inner=false;else if(whole&&/^[\w+#-]+$/.test(t.slice(open[1].length))||doc&&t===open[1]&&/^#{1,6}\s/.test(last))inner=true;else break}if(t)last=t;code.push(lines[i++])}
  return {lang,code:code.join("\n"),next:i+1};
}

// --- Ce que le panneau peut montrer ---
const LANG_NAMES={python:"Python",javascript:"JavaScript",typescript:"TypeScript",jsx:"React",tsx:"React",powershell:"PowerShell",ps1:"PowerShell",bash:"Shell",bat:"Batch Windows",batch:"Batch Windows",cmd:"Batch Windows",
  html:"HTML",css:"CSS",cpp:"C++",c:"C",csharp:"C#","c#":"C#",cs:"C#",java:"Java",kotlin:"Kotlin",kt:"Kotlin",rust:"Rust",go:"Go",sql:"SQL",json:"JSON",yaml:"YAML",yml:"YAML",xml:"XML",lua:"Lua",ruby:"Ruby",php:"PHP",
  swift:"Swift",dart:"Dart",perl:"Perl",julia:"Julia",r:"R",elixir:"Elixir",haskell:"Haskell",dockerfile:"Dockerfile",toml:"TOML",ini:"INI",markdown:"Markdown",md:"Markdown",csv:"CSV",diff:"Diff",arduino:"Arduino",ino:"Arduino",
  vhdl:"VHDL",vhd:"VHDL",verilog:"Verilog",assembly:"Assembleur",asm:"Assembleur",matlab:"MATLAB",text:"Texte",txt:"Texte",plaintext:"Texte"};
const fileName=lang=>(String(lang||"").match(/^(?:fichier|file):(.+)$/i)||[])[1]?.trim()||"";
function codeLang(lang){
  const name=fileName(lang);
  const l=(name?/^dockerfile$/i.test(name)?"dockerfile":(name.match(/\.([a-z0-9]+)$/i)||[])[1]||"":String(lang||"")).trim().toLowerCase();
  return RUN_ALIASES[l]||l;
}
const langName=lang=>LANG_NAMES[lang]||(lang?lang[0].toUpperCase()+lang.slice(1):"Code");
const lineCount=text=>text.split("\n").length;
const linesText=n=>n.toLocaleString("fr-FR")+(n>1?" lignes":" ligne");
const safeName=name=>name.replace(/[<>:"/\\|?*\x00-\x1f]/g,"_");
function artifactKind(lang){
  const l=codeLang(lang);
  if(["html","htm","xhtml"].includes(l))return "html";
  if(l==="svg")return "svg";
  if(["mermaid","mmd"].includes(l))return "mermaid";
  return null;
}
function artifactTitle(kind,code){
  const t=kind==="html"?(code.match(/<title[^>]*>([^<]{1,80})<\/title>/i)||[])[1]:kind==="svg"?"Dessin SVG":({graph:"Organigramme",flowchart:"Organigramme",sequencediagram:"Diagramme de séquence",gantt:"Diagramme de Gantt",classdiagram:"Diagramme de classes",statediagram:"Diagramme d'états","statediagram-v2":"Diagramme d'états",erdiagram:"Schéma de base de données",pie:"Camembert",mindmap:"Carte mentale",timeline:"Frise chronologique",journey:"Parcours utilisateur"}[(code.trim().split(/\s/)[0]||"").toLowerCase()]||"Schéma");
  return (t||"Page HTML").trim();
}
/** Fiche d'un bloc pour le panneau, ou null s'il ne s'y ouvre pas (graphique, PDF ou Word à fabriquer, bloc vide). */
function panelItem(lang,content){
  if(!content.trim()||/^(chart|graphique)$/i.test(String(lang||"").trim()))return null;
  const name=fileName(lang),kind=artifactKind(lang);
  if(kind)return {kind,lang:codeLang(lang),content,title:name||artifactTitle(kind,content),named:true};
  if(name&&BUILT.test(name))return null;
  // Beaucoup d'IA écrivent le nom du fichier en commentaire sur la première ligne.
  const first=(content.match(/^\s*(?:#|\/\/|--|;|\/\*)\s*([\w.-]+\.[a-z][a-z0-9]{0,5})\s*(?:\*\/)?\s*(?:\n|$)/i)||[])[1];
  return {kind:"code",lang:codeLang(lang),content,title:name||first||langName(codeLang(lang)),named:!!(name||first)};
}
function artifactsOfChat(){
  const out=[];
  state.messages.forEach((m,message)=>{
    if(m.role!=="assistant")return;
    const lines=String(m.content).replace(/\r\n?/g,"\n").split("\n");
    for(let i=0;i<lines.length;){
      const f=readFence(lines,i);if(!f){i++;continue}
      const item=panelItem(f.lang,f.code);if(item)out.push({...item,message});i=f.next;
    }
  });
  return out;
}

// --- Couleurs du code. Uniquement du texte découpé en morceaux : rien n'est interprété ni exécuté. ---
const words=s=>new Set(s.split(" "));
const C_WORDS="abstract as async await bool boolean break case catch char class const constexpr continue default defer delete do double else enum explicit export extends extern false final finally float fn for foreach friend from func function get go if impl implements import in inline instanceof int interface internal is let long loop match mod module mut namespace new nil null nullptr of operator override package private protected pub public readonly record ref return select self sealed set short signed sizeof static string struct super switch template this throw throws trait true try type typedef typeof undefined union unsafe unsigned use using val var virtual void volatile when where while with yield";
const HASH_WORDS="alias and as assert async await begin break case class continue def defmodule del do done elif else elseif elsif end ensure esac except export extends false fi finally for foreach from function global if import in include is lambda let library local match module my next nil none nonlocal not null or our param pass process puts raise require rescue return self set source struct sub then true try trap unless until use using var when where while with yield";
const SQL_WORDS="add all alter and as asc begin between by case check commit constraint create cross database default delete desc distinct drop else end exists foreign from full function grant group having if in index inner insert integer into is join key left like limit not null offset on or order outer primary procedure references replace returning right rollback select set table text then timestamp transaction trigger union unique update using values varchar view when where with";
const DASH_WORDS="and architecture begin break case class component constant data deriving do downto else elseif elsif end entity false for function generate generic if import in instance is let library local map module newtype nil not null of or others out port process repeat return signal then to true type until use variable when where while";
const D_STR=String.raw`"(?:\\.|[^"\\\n])*"?`,S_STR=String.raw`'(?:\\.|[^'\\\n])*'`,NUM=String.raw`\b(?:0x[\da-f_]+|\d[\d_]*(?:\.\d+)?(?:e[+-]?\d+)?)\w*\b`,WORD=String.raw`[@$]?[\p{L}_][\p{L}\p{N}_]*`;
const C_COM=String.raw`\/\/.*|\/\*[\s\S]*?(?:\*\/|(?![\s\S]))`,HASH_COM=String.raw`(?<![^\s;(])#.*`;
// « (?![\s\S]) » est la fin du texte : « $ » serait ici la fin d'une ligne.
// Longueurs bornées ({1,80}…) : un texte étrange ne doit jamais figer la page.
// Chaque famille : commentaires, textes entre guillemets, clés (avant « : » ou « = »), mots réservés.
const FAMILIES={
  c:{com:C_COM,str:D_STR+"|"+S_STR+"|`(?:\\\\[\\s\\S]|[^`\\\\])*`?",words:words(C_WORDS)},
  rust:{com:C_COM,str:D_STR+String.raw`|'(?:\\[^'\n]+|[^\\'\n])'`,words:words(C_WORDS)},
  python:{com:"#.*",str:`"""[\\s\\S]*?(?:"""|(?![\\s\\S]))|'''[\\s\\S]*?(?:'''|(?![\\s\\S]))|`+D_STR+"|"+S_STR,words:words(HASH_WORDS)},
  hash:{com:HASH_COM+String.raw`|<#[\s\S]*?(?:#>|(?![\s\S]))`,str:D_STR+"|"+S_STR,words:words(HASH_WORDS),any:true},
  php:{com:C_COM+"|"+HASH_COM,str:D_STR+"|"+S_STR,words:words(C_WORDS+" echo array fn global isset require include")},
  sql:{com:String.raw`--.*|\/\*[\s\S]*?(?:\*\/|(?![\s\S]))`,str:D_STR+"|"+S_STR,words:words(SQL_WORDS),any:true},
  dash:{com:String.raw`--\[\[[\s\S]*?(?:\]\]|(?![\s\S]))|\{-[\s\S]*?(?:-\}|(?![\s\S]))|--.*`,str:D_STR+String.raw`|'(?:\\.|[^'\\\n])'`,words:words(DASH_WORDS),any:true},
  asm:{com:";.*",str:D_STR+"|"+S_STR,words:words("section global extern db dw dd dq equ")},
  batch:{com:String.raw`^[ \t]*(?:rem\b|::).*`,str:D_STR,words:words("call cd copy del do echo else exist exit for goto if in not off on pause pushd popd set setlocal start"),any:true},
  matlab:{com:"%.*",str:D_STR+"|"+S_STR,words:words(HASH_WORDS)},
  json:{com:C_COM,key:String.raw`"(?:\\.|[^"\\\n])*"(?=\s{0,20}:)`,str:D_STR,words:words("true false null")},
  conf:{com:HASH_COM+String.raw`|^[ \t]*;.*`,key:String.raw`^[ \t]*(?:- {1,9})?[\w."'/-]{1,200}(?=[ \t]{0,20}[:=])|^[ \t]*\[.*\]`,str:D_STR+"|"+S_STR,words:words("true false null yes no on off")},
  css:{com:String.raw`\/\*[\s\S]*?(?:\*\/|(?![\s\S]))`,key:String.raw`(?<=[{;][ \t]{0,20}|^[ \t]{1,40})[\w-]{1,60}(?=\s{0,9}:[^{}\n]{0,300}(?:;|\}|$))|@[\w-]+`,str:D_STR+"|"+S_STR+String.raw`|#[\da-f]{3,8}\b`,words:words("important")},
  markup:{com:String.raw`<!--[\s\S]*?(?:-->|(?![\s\S]))|<!doctype[^>]{0,500}>?`,tag:String.raw`<\/?[a-z][\w:.-]*|\/?>`,key:String.raw`(?<![\w:@.-])[\w:@.-]{1,80}(?==["'])`,str:String.raw`(?<==)(?:"[^"]*"?|'[^']*'?)`,words:words("")},
};
const FAMILY_OF={};
for(const [f,list] of Object.entries({python:"python",rust:"rust",php:"php",sql:"sql",json:"json jsonc",css:"css scss less",markup:"html htm xhtml xml svg vue",asm:"assembly asm",matlab:"matlab octave",batch:"bat batch cmd",
  conf:"yaml yml toml ini conf env properties",hash:"bash powershell ps1 ruby perl r julia elixir dockerfile docker makefile cmake nim gdscript gd",dash:"lua haskell vhdl vhd ada elm",
  c:"javascript typescript jsx tsx mjs c h cpp hpp csharp c# cs java kotlin kt go swift dart scala groovy arduino ino verilog v sv zig glsl hlsl objective-c solidity"}))for(const l of list.split(" "))FAMILY_OF[l]=f;
const COLOR_LIMIT=200000;      // au-delà, le texte reste lisible mais sans couleurs
/** Découpe le code en morceaux [couleur, texte]. Mis bout à bout, ils redonnent exactement le code. */
function colorize(code,lang){
  const fam=lang==="diff"||lang==="patch"?"diff":FAMILY_OF[lang];
  if(!fam||code.length>COLOR_LIMIT)return [["",code]];
  if(fam==="diff")return code.split(/(?<=\n)/).map(l=>[/^(\+\+\+|---|@@|diff )/.test(l)?"com":l[0]==="+"?"str":l[0]==="-"?"del":"",l]);
  if(fam==="markup"){      // le contenu de <script> et <style> prend ses propres couleurs
    const out=[],re=/(<(script|style)\b[^>]{0,2000}>)([\s\S]*?)(?=<\/\2\s*>|$)/gi;let last=0,m;
    while((m=re.exec(code))){out.push(...pieces(code.slice(last,m.index)+m[1],"markup"),...pieces(m[3],m[2].toLowerCase()==="style"?"css":"c"));last=re.lastIndex;if(!m[0])re.lastIndex++}
    return [...out,...pieces(code.slice(last),"markup")];
  }
  return pieces(code,fam);
}
const FAMILY_RE={};
function pieces(code,fam){
  const f=FAMILIES[fam];
  const re=FAMILY_RE[fam]||=new RegExp(["com","tag","key","str"].filter(k=>f[k]).map(k=>`(?<${k}>${f[k]})`).concat(fam==="markup"?[]:[`(?<num>${NUM})`,`(?<word>${WORD})`]).join("|"),"gimu");
  const out=[];let last=0;
  for(const m of code.matchAll(re)){
    if(!m[0])continue;
    let cls=Object.keys(m.groups).find(k=>m.groups[k]!==undefined);
    if(cls==="word"){const w=f.any?m[0].toLowerCase():m[0].replace(/^(True|False|None)$/,x=>x.toLowerCase());cls=f.words.has(w)?"kw":/^\s*\(/.test(code.slice(m.index+m[0].length,m.index+m[0].length+3))?"fn":""}
    if(m.index>last)out.push(["",code.slice(last,m.index)]);
    out.push([cls,m[0]]);last=m.index+m[0].length;
  }
  if(last<code.length)out.push(["",code.slice(last)]);
  return out;
}
/** Remplit l'élément avec une ligne numérotée par ligne de code. Les numéros sont dessinés par le style : ils ne se copient pas. */
function drawCode(target,code,lang){
  const box=el("code");box.style.setProperty("--digits",String(lineCount(code)).length);let line=el("span","cl");
  for(const [cls,text] of colorize(code,lang)){
    text.split("\n").forEach((part,i)=>{if(i){line.append("\n");box.append(line);line=el("span","cl")}if(part)line.append(cls?el("span","c-"+cls,part):part)});
  }
  box.append(line);target.replaceChildren(box);target.scrollTop=target.scrollLeft=0;
}

// --- Le panneau ---
const art={items:[],current:null,code:false};
function renderArtifactVersions(){
  const sel=$("artifact-version");sel.replaceChildren();
  art.items=artifactsOfChat();
  if(art.current&&!art.items.some(x=>x.content===art.current.content))art.items.push(art.current);
  const counts={};
  art.items.forEach((a,i)=>{
    const n=counts[a.title]=(counts[a.title]||0)+1;
    sel.append(new Option(a.title+(n>1?(a.named===false?" · bloc ":" · version ")+n:""),String(i)));
  });
  const idx=art.items.findIndex(x=>x===art.current||x.content===art.current?.content);
  if(idx>=0)sel.value=String(idx);
  sel.disabled=art.items.length<2;
}
async function showArtifact(){
  const a=art.current;if(!a)return;
  const only=a.kind==="code",code=only||art.code,lang=a.lang||a.kind,runtime=RUN_ALIASES[lang]||lang;
  const text=atelier.text(a);      // page retouchée dans l'atelier, ou bloc tel quel
  if(art.drawn!==text){drawCode($("artifact-code"),text,lang);$("artifact-output").replaceChildren();art.drawn=text}
  $("artifact-code").classList.toggle("hidden",!code);$("artifact-frame").classList.toggle("hidden",code);
  $("artifact-tab-code").classList.toggle("active",code);$("artifact-tab-preview").classList.toggle("active",!code);
  $("artifact-tabs").classList.toggle("hidden",only);$("artifact-reload").classList.toggle("hidden",code);$("artifact-wrap").classList.toggle("hidden",!code);
  $("artifact-output").classList.toggle("hidden",!code);
  for(const id of ["artifact-run","artifact-studio"])$(id).classList.toggle("hidden",!code||!RUNNABLE.has(runtime));
  $("artifact-foot-text").textContent=code?langName(lang)+" · "+linesText(lineCount(text)):"Aperçu isolé : sans accès à tes fichiers, à Atlas ni au réseau local.";
  if(only)$("artifact-frame").removeAttribute("src");
  atelier.toggle(a.kind==="html"&&!code);
  if(!code){
    try{const r=a.kind==="html"?await atelier.show(a):await api("/api/artifacts",{kind:a.kind,content:a.content,title:a.title});if(art.current===a&&!art.code)$("artifact-frame").src=r.url}
    catch(e){if(art.current!==a)return;$("artifact-frame").removeAttribute("src");art.code=true;showArtifact();popError(e)}
  }
}
function openArtifact(a,code=false){
  art.current=a;art.code=code;
  $("artifact-panel").classList.remove("hidden");document.querySelector(".shell").classList.add("with-artifact");
  renderArtifactVersions();showArtifact();
}
function closeArtifact(){
  $("artifact-panel").classList.add("hidden");
  document.querySelector(".shell").classList.remove("with-artifact","artifact-wide");$("artifact-frame").removeAttribute("src");const opened=art.current;art.current=art.drawn=null;if(opened)atelier.toggle(false);
}
/** Ce qui s'ouvre tout seul à la fin d'une réponse : un aperçu, ou le nouveau code quand le panneau montrait déjà du code. */
function latestArtifactOf(msg){
  const i=state.messages.indexOf(msg),mine=artifactsOfChat().filter(a=>a.message===i),last=l=>l[l.length-1]||null;
  return last(mine.filter(a=>a.kind!=="code"))||(art.current?last(mine):null);
}

// --- Dans la discussion : bouton d'ouverture, et version courte des longs programmes ---
const LONG_CODE=30;
/** Ouvre le bloc à droite. Une fenêtre qui le recouvrirait est fermée, et le bloc reste visible dans la discussion rétrécie. */
function openBeside(node,item,code){node.closest("dialog")?.close();openArtifact(item,code);node.closest(".code-block")?.scrollIntoView({block:"nearest"})}
function sideButton(item){
  const preview=item.kind!=="code",b=iconButton(preview?"eye":"panel-right",preview?"Aperçu":"Ouvrir à droite",()=>openBeside(b,item,false),"open-side");
  b.title=preview?"Afficher dans le panneau de droite":"Lire ce code en grand dans le panneau de droite";return b;
}
/** Un long bloc n'occupe plus toute la discussion : son début reste visible, la suite s'ouvre à droite ou sur place. */
function shorten(wrap,pre,item){
  const n=lineCount(item.content);if(n<=LONG_CODE)return;
  wrap.classList.add("long");const bar=el("div","code-more");
  const side=iconButton("panel-right","Voir les "+linesText(n)+" à droite",()=>openBeside(side,item,true));side.title="Ouvrir le code entier dans le panneau de droite";
  const here=button("Tout afficher ici",()=>{const long=wrap.classList.toggle("long");here.textContent=long?"Tout afficher ici":"Réduire";if(long)wrap.scrollIntoView({block:"nearest"})});here.title="Déplier ou replier ce bloc dans la discussion";
  bar.append(side,here);pre.after(bar);
}

{
  const on=(id,fn,type="click")=>document.getElementById(id).addEventListener(type,fn);
  on("artifact-close",closeArtifact);
  on("artifact-tab-preview",()=>{art.code=false;showArtifact()});
  on("artifact-tab-code",()=>{art.code=true;showArtifact()});
  on("artifact-reload",()=>{art.code=false;showArtifact()});
  on("artifact-wide",()=>{
    const wide=document.querySelector(".shell").classList.toggle("artifact-wide");$("artifact-wide").setAttribute("aria-pressed",wide);
  });
  on("artifact-version",()=>{const a=art.items[Number($("artifact-version").value)];if(a){art.current=a;showArtifact()}},"change");
  on("artifact-copy",()=>{if(art.current)copyText(atelier.text(art.current),$("artifact-copy"))});
  on("artifact-download",async()=>{
    const a=art.current;if(!a)return;const ext={html:"html",svg:"svg",mermaid:"mmd"}[a.kind]||codeExtension(a.lang);
    const name=/\.[a-z0-9]+$/i.test(a.title)||ext==="Dockerfile"?(ext==="Dockerfile"?ext:a.title):(a.kind==="code"?"programme":a.title)+"."+ext;
    const content=a.kind==="html"?await atelier.finished(a).catch(e=>{popError(e);return null}):a.content;if(content===null)return;
    downloadBlob(safeName(name),new Blob([content],{type:a.kind==="svg"?"image/svg+xml":"text/plain;charset=utf-8"}));
  });
  on("artifact-run",()=>{
    const a=art.current;if(!a)return;const out=el("pre","run-output");$("artifact-output").replaceChildren(out);
    runCode(RUN_ALIASES[a.lang]||a.lang,a.content,out,$("artifact-run"));
  });
  on("artifact-studio",()=>{const a=art.current;if(a)toStudio(RUN_ALIASES[a.lang]||a.lang,a.content)});
  const wrap=v=>{document.getElementById("artifact-code").classList.toggle("wrap",v);document.getElementById("artifact-wrap").setAttribute("aria-pressed",v)};
  wrap(localStorage.getItem("atlas-code-wrap")==="1");
  on("artifact-wrap",()=>{const v=!$("artifact-code").classList.contains("wrap");localStorage.setItem("atlas-code-wrap",v?"1":"0");wrap(v)});
  // Échap ferme le panneau, sauf si la touche sert déjà ailleurs : arrêter une réponse, fermer une fenêtre, annuler une modification.
  document.addEventListener("keydown",e=>{
    if(e.key!=="Escape"||e.defaultPrevented||!art.current||state.busy||document.querySelector("dialog[open]")||e.target.closest?.(".edit-box"))return;
    e.preventDefault();closeArtifact();
  });
}
