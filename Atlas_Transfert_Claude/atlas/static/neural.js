"use strict";
// Atlas Neural Live (v0.59.0) : l'activité mesurée d'Atlas, en 3D. Chaque point est un élément réel, chaque lien une relation réelle, chaque impulsion un échange qui vient d'avoir lieu. Les boules du processeur et de la carte graphique suivent leur occupation mesurée.
// Se suffit à lui-même : il sert dans Atlas (menu, fenêtre du noyau, vue plein écran) et dans la fenêtre de surveillance.
window.NeuralLive=(()=>{
  // Places de départ. Chaque région prend ensuite la place qu'il lui faut, et écarte ses voisines : voir settle().
  const REGIONS={coeur:{name:"Cœur d'Atlas",c:[[1,.84,.28],[.54,.38,0]],at:[0,0,0],r:15},orch:{name:"Orchestration",c:[[.66,.82,1],[.20,.33,.55]],at:[0,52,8],r:22},calcul:{name:"Calcul CPU et GPU",c:[[.26,.60,1],[.07,.36,.84]],at:[-76,-3,14],r:22},ia:{name:"Modèles et experts",c:[[1,.56,.20],[.66,.27,0]],at:[-58,33,-16],r:20},appr:{name:"Apprentissage",c:[[.36,.90,.50],[.05,.45,.20]],at:[49,40,16],r:22},
    routes:{name:"Routes d'Atlas",c:[[1,1,.08],[.45,.45,0]],at:[-24,74,20],r:9},mem:{name:"Mémoire",c:[[.70,.47,1],[.46,.21,.80]],at:[74,11,-10],r:22},lex:{name:"Lexique",c:[[1,.20,.92],[.64,0,.50]],at:[69,-22,12],r:14},skills:{name:"Skills et agents",c:[[.76,.93,.26],[.35,.46,0]],at:[36,-46,-12],r:14},res:{name:"Réseau",c:[[.13,.85,.92],[0,.42,.50]],at:[-11,-51,18],r:20},stock:{name:"Stockage",c:[[.60,.69,.82],[.35,.41,.51]],at:[-54,-37,-14],r:18},pcs:{name:"Autres PC",c:[[.93,.94,.98],[.22,.26,.33]],at:[150,4,0],r:12}};
  const PARTS={calcul:"calcul",coeur:"coeur",mem:"mem",skills:"skills",lex:"lex"};       // couleurs des éléments d'un autre PC : les mêmes que sur celui-ci
  // Chaque couleur va par deux : sur fond sombre, puis sur fond clair.
  const GPU=[[.16,.86,.74],[0,.45,.38]],LOST=[[1,.32,.28],[.72,.10,.08]],ASLEEP=[[.5,.55,.63],[.52,.56,.62]],CHOSEN=[[1,1,1],[.08,.12,.18]],BORN=[[1,.84,.28],[.54,.38,0]],HALO={o:[[1,.52,.05],[.88,.36,0]],r:[[1,.22,.20],[.78,.05,.05]]},TYPES={INF:"Inférence",CALC:"Calcul",ROUTE:"Choix d'un expert",MEM:"Mémoire",APP:"Apprentissage",SYNC:"Synchronisation",PKT:"Paquet",ETAT:"Activité"},LABEL={ETAT:"ÉTAT"},STATES={ok:"Reçu",envoi:"Envoyé",flux:"En cours",erreur:"Erreur"},LIFE={a:"Actif",v:"En veille",h:"Hors ligne"};
  const LINKS=["Contient","Lancé par","Calcule sur","Occupe la mémoire de","Connecté à","Suivi de","S'appuie sur","Rangé dans","Hébergé par","A appris de","Échange avec","Va avec","Raccourcit"];
  // Liens dont le poids est un travail mesuré : calcule sur, rangé dans, échange avec, et les cœurs ou moteurs d'une puce. Une place occupée en mémoire n'est pas un transfert.
  const FLOWS=new Set([0,2,7,10]),BALLS=4,MAXFLOW=480,STEP=.45,KEEP=20,GRAINS=420,FULL=400;
  // Taille de la boule de neurones d'une couche.
  const ball=n=>n<=FULL?1+.13*Math.sqrt(n):3.6*Math.cbrt(n/FULL),room=n=>Math.max(ball(n),1.8+.24*Math.sqrt(Math.min(GRAINS,n)));
  const PROFILES={low:{fps:15,cells:500,ratio:.7},medium:{fps:30,cells:2500,ratio:1},high:{fps:45,cells:6000,ratio:1},max:{fps:60,cells:300000,ratio:1},auto:{fps:30,cells:4000,ratio:1}};
  const saved=(key,fallback)=>{try{return localStorage.getItem("atlas-neural-"+key)||fallback}catch{return fallback}};
  const save=(key,value)=>{try{localStorage.setItem("atlas-neural-"+key,value)}catch{}};
  // Qualité choisie : gardée par Atlas, car l'adresse de la page change à chaque démarrage.
  const chosenQuality=()=>{const q=document.documentElement.dataset.neural;return Object.hasOwn(PROFILES,q||"")?q:"auto"};
  // Au-delà de HEAVY ms pour finir une image, la carte graphique peine. Au-delà de STUCK, le dessin est allégé d'un coup.
  const HEAVY=45,STUCK=1000,STRAIN=12,LEAST=1/32;
  const CURVE=6,FAR=184,LATE=1.25,HISTORY=31,ROWS=160,still=matchMedia("(prefers-reduced-motion: reduce)");
  const make=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n};
  const count=n=>n.toLocaleString("fr-FR"),plural=(n,one,many)=>count(n)+" "+(n>1?many:one),young=n=>n.fresh>0&&Date.now()/1000-n.born<86400;
  const ago=t=>{const m=Math.max(0,Math.round((Date.now()/1000-t)/60));return m<1?"à l'instant":m<60?`il y a\u00a0${m}\u00a0min`:`il y a\u00a0${Math.round(m/60)}\u00a0h`};
  const css=c=>`rgb(${c.map(v=>Math.round(v*255)).join(" ")})`,mix=(a,b,t)=>a+(b-a)*t,clamp=(v,a,b)=>Math.min(b,Math.max(a,v));
  const bytes=n=>{if(n==null)return"–";let u=0;while(n>=1024&&u<3){n/=1024;u++}return(u&&n<100?n.toFixed(1):Math.round(n)).toString().replace(".",",")+" "+["o","Ko","Mo","Go"][u]};
  const clock=t=>{const d=new Date(t*1000);return d.toLocaleTimeString("fr-FR")+","+String(d.getMilliseconds()).padStart(3,"0")};
  /** Suite de nombres propre à un nom : le même élément retrouve toujours la même place. */
  function dice(text){let h=2166136261;for(let i=0;i<text.length;i++)h=Math.imul(h^text.charCodeAt(i),16777619);return()=>{h=Math.imul(h^h>>>15,2246822519);h=Math.imul(h^h>>>13,3266489917);h^=h>>>16;return(h>>>0)/4294967296}}

  // ---------------------------------------------------------------- une seule lecture par page, partagée par toutes ses vues
  class Feed{
    constructor(){this.views=new Set();this.nodes=[];this.links=[];this.index=new Map();this.place=new Map();this.version=-1;this.after=0;this.a=[];this.s="";this.w=[];this.l=[];this.samples=[];this.events=[];this.wait=[];this.selected="";this.opened="";this.spot=new Map();this.zones={};this.scene={at:[0,0,0],r:FAR/1.95};this.grains={};this.halo={};this.pale=new Set();this.trail=null;this.route=[];this.moving=false;this.detail=null;this.totals=null;this.first=true;this.timer=0;this.error="";
      document.addEventListener("visibilitychange",()=>this.tick())}
    get token(){return document.querySelector('meta[name="atlas-token"]')?.content||""}
    add(view){this.views.add(view);if(this.nodes.length)view.topology();this.tick()}
    remove(view){this.views.delete(view)}
    /** Vues que quelqu'un peut voir. La petite vue du menu se contente d'une mesure toutes les deux secondes. */
    seen(){return document.hidden?[]:[...this.views].filter(v=>v.visible())}
    tick(){clearTimeout(this.timer);const seen=this.seen();if(!this.views.size)return;if(!seen.length){this.timer=setTimeout(()=>this.tick(),1500);return}
      const start=performance.now();this.read().finally(()=>{this.timer=setTimeout(()=>this.tick(),Math.max(150,(seen.some(v=>!v.mini)?1000:2000)-(performance.now()-start)))})}
    async get(path){const r=await fetch(path,{headers:{"X-Local-Token":this.token}});if(!r.ok)throw Error((await r.json().catch(()=>({}))).error||"Atlas ne répond pas.");return r.json()}
    async read(){
      if(this.busy)return;this.busy=true;
      try{
        const q=new URLSearchParams({after:this.after,version:this.version,selected:this.selected,opened:this.opened,density:this.seen().find(v=>!v.mini)?.density||""});const d=await this.get("/api/neural?"+q);this.error="";this.dress(d.theme);if(d.count<this.after){this.events=[];this.wait=[]}
        this.real=d.density==="max";this.grains=d.grains||{};this.halo=d.halo||{};this.pale=new Set(d.pale||[]);if(d.nodes){this.version=d.version;this.nodes=d.nodes.map(([id,r,k,n,p,z,born=0,neurons=0,fresh=0],i)=>({id,r,k,n,p,z,born,neurons,fresh,i,kids:[]}));this.links=d.links;this.index=new Map(this.nodes.map(n=>[n.id,n]));for(const n of this.nodes)if(n.p>=0)this.nodes[n.p].kids.push(n.i);this.layout()}
        if(d.a.length===this.nodes.length){this.a=d.a;this.s=d.s;this.w=d.w;this.l=d.l;this.samples.push({t:d.time,index:this.index,a:d.a});if(this.samples.length>HISTORY)this.samples.shift()}
        this.totals=d.totals;this.resources=d.resources||[];this.births=d.births;this.cost=d.cost;this.notes=d.notes;this.detail=d.detail||null;this.after=d.count;this.follow(d.trail);
        const drift=Date.now()/1000-d.time,now=performance.now()/1000;
        if(this.first){this.events=d.events.slice(-ROWS);this.first=false}else for(const e of d.events)this.wait.push([Math.max(now,now+(e.t+drift-Date.now()/1000)+LATE),e]);
        for(const v of this.views){if(d.nodes)v.topology();v.values()}
      }catch(e){this.error=e.message||"Atlas ne répond pas.";for(const v of this.views)v.values()}
      finally{this.busy=false}
    }
    /** La fenêtre séparée suit le thème choisi dans Atlas, même quand elle est déjà ouverte. */
    dress([mode,palette]){if(!document.body.classList.contains("nl-page"))return;const now=document.documentElement.dataset;for(const [k,v] of [["theme",mode],["palette",palette]])if(v)now[k]=v;else delete now[k]}
    /** Les échanges sortent à l'écran dans l'ordre et au rythme où ils ont eu lieu, avec le même retard d'une seconde pour l'impulsion et pour la ligne du tableau. */
    release(now){let n=0;while(this.wait.length&&this.wait[0][0]<=now){const e=this.wait.shift()[1];this.events.push(e);n++;for(const v of this.views)v.pulse(e,now)}if(n){if(this.events.length>ROWS)this.events.splice(0,this.events.length-ROWS);for(const v of this.views)v.rows()}}
    /** Le chemin de la dernière réponse : chaque étape s'allume à son tour, puis tout s'éteint un moment après la fin. */
    follow(t){const now=performance.now()/1000;if(!t||t.over!=null&&t.over>KEEP){this.trail=t||null;this.route=[];return}if(this.trail?.n!==t.n||!this.route.length)this.route=t.steps.map((id,i)=>({id,at:t.age>30?now:now+i*STEP}));this.trail=t}
    /** L'élément nommé par un échange, ou celui qui le contient s'il n'est pas dessiné. */
    find(id){let n=this.index.get(id);while(!n&&id.includes(":")){id=id.slice(0,id.lastIndexOf(":"));n=this.index.get(id)||this.index.get(id.replace(/^(couche|expert):/,"m:"))}return n}
    layout(){
      const near=(list,p)=>{let m=1e9;for(let i=0,step=Math.max(1,Math.floor(list.length/128));i<list.length;i+=step){const q=list[i];m=Math.min(m,(q[0]-p[0])**2+(q[1]-p[1])**2+(q[2]-p[2])**2)}return m},around=new Map();
      const pick=(id,box,center,test,radius)=>{const list=around.get(box)||around.set(box,[]).get(box),d=dice(id);let best=null,far=-1;for(let k=0;k<14;k++){const u=2*d()-1,a=2*Math.PI*d(),s=Math.sqrt(1-u*u),r=radius(d()),p=[center[0]+r*s*Math.cos(a),center[1]+r*u*.86,center[2]+r*s*Math.sin(a)],m=near(list,p)*(test?test(p):1);if(m>far){far=m;best=p}}list.push(best);return best};
      for(const n of this.nodes){const p=this.place.get(n.id);if(p){const box=n.p>=0&&this.nodes[n.p].r===n.r&&n.z?this.nodes[n.p].id:"="+n.r;(around.get(box)||around.set(box,[]).get(box)).push(p)}}
      for(const n of this.nodes){
        const parent=n.p>=0?this.nodes[n.p]:null,zone=REGIONS[n.r]||REGIONS.orch;
        if(!this.place.has(n.id)){
          let p;
          if(!parent||parent.r!==n.r||!n.z)p=pick(n.id,"="+n.r,zone.at,null,v=>zone.r*(.2+.8*Math.cbrt(v)));
          else{const c=this.place.get(parent.id),k=parent.kids.length;
            if(n.k==="Couche neuronale"){const i=parent.kids.indexOf(n.i),a=i*.42;p=[c[0]+Math.cos(a)*9,c[1]+(i/k-.5)*20,c[2]+Math.sin(a)*9]}      // les couches se suivent : une spirale, dans leur ordre
            else{const size=Math.min(24,1.6+Math.sqrt(k)*(n.z===2?.95:1.35)),out=q=>1+.5*Math.sign((q[0]-c[0])*(c[0]-zone.at[0])+(q[1]-c[1])*(c[1]-zone.at[1]));p=pick(n.id,parent.id,c,out,v=>size*(.45+.55*Math.sqrt(v)))}}
          this.place.set(n.id,p);
        }
        const part=n.r==="pcs"&&n.id.includes("/")?n.id.split("/")[1]:"";n.c=part==="gpu"||/graphique|vidéo/.test(n.k)&&n.r==="calcul"?GPU:part?REGIONS[PARTS[part]||"pcs"].c:zone.c;
      }
      if(this.place.size>this.nodes.length+4000)for(const id of [...this.place.keys()])if(!this.index.has(id)){this.place.delete(id);this.spot.delete(id)}
      this.settle();
    }
    /** Les branches ne sont pas fixes : une branche qui grossit écarte celles qu'elle touche. Le calcul part toujours des places d'origine : quand elle rétrécit, tout revient. Branche par branche, puis région par région, jamais point par point. */
    settle(){
      const {nodes}=this,place=id=>this.place.get(id),inside=n=>n.p>=0&&nodes[n.p].r===n.r&&n.z>0,minus=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],long=v=>Math.hypot(v[0],v[1],v[2]);
      const apart=(items,turns,gap,flat)=>{
        const big=items.filter(x=>x.R>2.4),order=[...big,...items.filter(x=>x.R<=2.4)];if(!big.length||items.length<2)return;
        for(let t=0;t<turns;t++){let hit=false;if(flat)for(const x of items)for(let i=0;i<3;i++)x.o[i]=mix(x.o[i],x.from[i],.04);
          for(let i=0;i<big.length;i++)for(let j=i+1;j<order.length;j++){const a=big[i],b=order[j],d=minus(b.o,a.o);if(flat)d[2]*=.3;let len=long(d);const need=a.R+b.R+gap;if(len>=need-.05)continue;hit=true;if(len<.01){d[0]=i%2?1:-1;d[1]=.3;d[2]=0;len=long(d)}
            const ma=a.fixed?1e9:a.R**2,mb=b.fixed?1e9:b.R**2,k=(need-len)/len*(flat?.9:.6);for(let v=0;v<3;v++){const m=d[v]*k;a.o[v]-=m*mb/(ma+mb);b.o[v]+=m*ma/(ma+mb)}}
          if(!hit)break}};
      const size=n=>{const g=this.grains[n.i],own=g?this.real||n.r==="pcs"&&n.id.endsWith("/coeur")?room(g[0]):1.8+.24*Math.sqrt(Math.min(GRAINS,g[0])):n.neurons&&!n.kids.length?ball(n.neurons):.6,kids=n.kids.map(i=>nodes[i]).filter(inside);let far=own;
        for(const k of kids){size(k);k.o=minus(place(k.id),place(n.id))}
        if(g||own>1.5)for(const k of kids){const l=long(k.o)||1,need=own+k.R;if(l<need)k.o=k.o.map(v=>v/l*need)}
        if(n.kids.length>1&&!kids.some(k=>k.k==="Couche neuronale"))apart(kids,18,.6,false);
        for(const k of kids)far=Math.max(far,.88*(long(k.o)+k.R));n.R=far>2?Math.ceil(far):far};
      const zones=[];
      for(const [key,z] of Object.entries(REGIONS)){const roots=nodes.filter(n=>n.r===key&&!inside(n));if(!roots.length){delete this.zones[key];continue}
        for(const n of roots){size(n);n.o=minus(place(n.id),z.at)}apart(roots,30,1.2,false);
        const R=Math.max(8,Math.ceil(.86*Math.max(...roots.map(n=>long(n.o)+n.R))));zones.push({key,R,from:z.at,o:[...z.at],fixed:key==="coeur",roots})}
      const main=zones.filter(z=>z.key!=="pcs");apart(main,60,2,true);
      // Les autres PC restent à côté, au-delà de tout ce qui appartient à celui-ci.
      const edge=Math.max(60,...main.map(z=>z.o[0]+z.R)),other=zones.find(z=>z.key==="pcs");if(other)other.o=[edge+other.R+16,4,0];
      let moved=false;const steady=(old,to)=>old&&Math.hypot(old[0]-to[0],old[1]-to[1],old[2]-to[2])<.5?old:to;         // un frémissement ne déplace rien
      const put=(n,base,from)=>{const to=steady(n.to||this.aim?.get(n.id),[base[0]+n.o[0],base[1]+n.o[1],base[2]+n.o[2]]);n.to=to;let at=this.spot.get(n.id);if(!at){at=from?[from[0]+n.o[0],from[1]+n.o[1],from[2]+n.o[2]]:[...to];this.spot.set(n.id,at)}n.at=at;if(at.some((v,i)=>Math.abs(v-to[i])>.03))moved=true;for(const i of n.kids)if(inside(nodes[i]))put(nodes[i],to,at)};
      for(const z of zones){const was=this.zones[z.key],to=steady(was?.to,z.o);this.zones[z.key]={to,at:was?was.at:[...to],r:z.R};for(const n of z.roots)put(n,to,was?.at)}
      this.aim=new Map(nodes.map(n=>[n.id,n.to]));this.moving=moved;
      const list=Object.values(this.zones),span=i=>[Math.min(...list.map(z=>z.to[i]-z.r)),Math.max(...list.map(z=>z.to[i]+z.r))],[x0,x1]=span(0),[y0,y1]=span(1);
      this.scene={at:other?[(x0+x1)/2,(y0+y1)/2,0]:[0,0,0],r:other?Math.max((x1-x0)/2*.82,(y1-y0)/2*1.12):Math.max(x1*.82,-x0*.82,y1*1.12,-y0*1.12)};
    }
    /** Mouvement lent vers la nouvelle place, puis arrêt. */
    drift(now){
      const step=Math.min(.12,now-(this.moved||now));this.moved=now;if(!this.moving||step<=0)return;let more=false;const k=still.matches?1:1-Math.exp(-step*1.1);
      const slide=x=>{const d=[0,1,2].map(i=>x.to[i]-x.at[i]),len=Math.hypot(...d);if(len<.03){if(len)for(let i=0;i<3;i++)x.at[i]=x.to[i];return}const f=still.matches?1:Math.min(k,step*16/len);for(let i=0;i<3;i++)x.at[i]+=d[i]*f;more=true};
      for(const n of this.nodes)slide(n);for(const z of Object.values(this.zones))slide(z);this.moving=more;
    }
    /** Neurones des réseaux créés par Atlas, autour de leur couche ou de leur PC. ``real`` : un point par neurone et par élément de la mémoire, PC reliés compris ; sinon un échantillon. Les nouveaux neurones sont à la fin de leur couche, comme dans le réseau. */
    neurons(max,real){
      const cells=this.nodes.filter(n=>n.neurons&&!n.kids.length&&n.p>=0&&this.nodes[n.p].neurons).map(n=>({n,total:n.neurons,fresh:n.fresh||0,r:ball(n.neurons)}));
      // Essais et anciens réseaux, dans « Apprentissage » : leur part est séparée, les réseaux en service n'y perdent aucun point.
      const tries=this.nodes.filter(n=>n.neurons&&n.r==="appr"&&!n.kids.length).map(n=>({n,total:n.neurons,fresh:0,r:ball(n.neurons),tried:true}));
      const others=this.clouds(true),store=real?this.clouds(false):[];if(real)cells.push(...others);
      const sum=list=>list.reduce((t,g)=>t+g.total,0),share=list=>{const each=Math.max(1,Math.ceil(sum(list)/max));for(const g of list){g.each=each;g.shown=Math.max(1,Math.round(g.total/each))}return each};
      // Deux parts séparées : une très grande mémoire ne retire aucun neurone.
      const each=share(cells),storeEach=share(store),triesEach=share(tries),groups=[...cells,...tries,...store];let start=0;for(const g of groups){g.start=start;start+=g.shown}
      const data=new Float32Array(start*4);
      for(const {n,total:all,fresh,each:one,shown,start:from,r} of groups){const born=fresh?Math.max(1,Math.round(fresh/one)):0,turn=dice(n.id)();
        // Un petit groupe est une bulle. Un grand remplit sa boule : ses points gardent de la place entre eux.
        for(let j=0;j<shown;j++){const full=all>FULL,y=1-2*(full?j*.7548776662%1:(j+.5)/shown),z=Math.sqrt(1-y*y),a=(turn+(full?j*.569840291%1:j*.381966))*6.28319,l=full?r*Math.cbrt((j+.5)/shown):r,k=(from+j)*4;data[k]=l*z*Math.cos(a);data[k+1]=l*y;data[k+2]=l*z*Math.sin(a);data[k+3]=j>=shown-born?1:0}}
      const away=sum(others);return{each,storeEach,triesEach,tried:sum(tries),total:sum(cells),own:real?sum(cells)-away:sum(cells),away,groups,data,real,key:real?this.cloudKey():""};
    }
    /** Ce que le serveur compte sans en faire des éléments. ``neurons`` : les neurones des autres PC ; sinon la mémoire, l'index, et le reste des autres PC. */
    clouds(neurons){return Object.entries(this.grains).filter(([i])=>this.nodes[i]&&(this.nodes[i].r==="pcs"&&this.nodes[i].id.endsWith("/coeur"))===neurons).map(([i,g])=>({n:this.nodes[i],total:g[0],fresh:0,r:room(g[0]),grains:!neurons}))}
    cloudKey(){return Object.entries(this.grains).map(([i,g])=>i+":"+g[0]).join()}
    path(n){const out=[];for(let x=n;x;x=x.p>=0?this.nodes[x.p]:null)out.unshift(x);return out}
  }
  const feed=new Feed();

  // ---------------------------------------------------------------- dessin
  const CELLS=`#version 300 es
in vec4 cell;uniform mat4 view;uniform vec3 centre;uniform vec4 plain,gold;uniform float scale,most;out vec4 c;out float kind;
void main(){gl_Position=view*vec4(centre+cell.xyz,1.);gl_PointSize=clamp((cell.w>.5?.75:.5)*scale/gl_Position.w,1.6,most);c=cell.w>.5?gold:plain;kind=4.;}`;
  const POINTS=[`#version 300 es
in vec3 at;in vec4 color;in vec2 look;uniform mat4 view;uniform float scale;out vec4 c;out float kind;
void main(){gl_Position=view*vec4(at,1.);float s=look.x*scale/gl_Position.w;gl_PointSize=clamp(s>70.?70.+(s-70.)*.3:s,1.6,170.);c=color;kind=look.y;}`,`#version 300 es
precision mediump float;in vec4 c;in float kind;uniform float ink;out vec4 o;
void main(){vec2 p=gl_PointCoord*2.-1.;float d=length(p);if(d>1.)discard;float a;
if(kind<.5){float core=smoothstep(.24,.15,d),halo=pow(1.-d,3.);a=core*.95+halo*.6;o.rgb=mix(c.rgb,vec3(1.),core*.5*min(1.,c.a))*a*c.a;}
else if(kind<1.5){a=smoothstep(.08,.03,abs(d-.24))*.85+pow(1.-d,3.)*.2;o.rgb=c.rgb*a*c.a;}
else if(kind<2.5){a=smoothstep(.07,.02,abs(d-.62));o.rgb=c.rgb*a*c.a;}
else if(kind>4.5){a=smoothstep(.17,.09,abs(d-.7));o.rgb=c.rgb*a*c.a;}
else{a=smoothstep(.42,.1,d)+pow(1.-d,2.)*.7;o.rgb=mix(c.rgb,vec3(1.),kind<3.5?.55:.1)*a*c.a;}
if(ink>.5){float k=min(1.,a*c.a);o=vec4(c.rgb*k,k);return;}
o.rgb=min(o.rgb,1.);o.a=max(o.r,max(o.g,o.b));}`],LINES=[`#version 300 es
in vec3 at;in vec4 color;uniform mat4 view;out vec4 c;void main(){gl_Position=view*vec4(at,1.);c=color;}`,`#version 300 es
precision mediump float;in vec4 c;uniform float ink;out vec4 o;void main(){o.rgb=c.rgb*c.a;o.a=ink>.5?c.a:max(o.r,max(o.g,o.b));}`];
  /** Courbe d'un lien : elle s'écarte un peu du centre, toujours de la même façon. */
  function bend(a,b,t,out){const u=1-t,mx=(a[0]+b[0])/2,my=(a[1]+b[1])/2,mz=(a[2]+b[2])/2,len=Math.hypot(a[0]-b[0],a[1]-b[1],a[2]-b[2]),k=.16*Math.min(1,len/40),cx=mx*(1+k),cy=my*(1+k),cz=mz+len*.12;out[0]=u*u*a[0]+2*u*t*cx+t*t*b[0];out[1]=u*u*a[1]+2*u*t*cy+t*t*b[1];out[2]=u*u*a[2]+2*u*t*cz+t*t*b[2];return out}

  class View{
    /** mini : petite vue du menu, sans texte ni souris. */
    constructor(box,{mini=false,changed=()=>{},rows=()=>{},focused=()=>{}}={}){
      Object.assign(this,{box,mini,changed,onrows:rows,focused});
      this.canvas=make("canvas","nl-canvas");this.top=make("canvas","nl-labels");box.append(this.canvas,this.top);this.skin();
      this.cam={yaw:.1,pitch:.16,dist:mini?186:FAR,at:[0,0,0]};this.goal={...this.cam,at:[0,0,0]};this.turn=!still.matches;this.aimed=true;this.pulses=[];this.flows=new Map();this.flowing=0;this.flash=new Map();this.now=new Float32Array(0);this.focus=null;this.hover=null;this.off=new Set();this.last=0;this.density=chosenQuality();this.quality=PROFILES[this.density].ratio;this.slow=0;this.share=1;this.strain=0;this.gpu=0;this.mark=null;this.frames=0;this.spent=0;
      this.gl=this.canvas.getContext("webgl2",{antialias:!mini,alpha:true,premultipliedAlpha:true,powerPreference:"low-power"});if(this.gl)this.setup();else this.flat=this.canvas.getContext("2d");
      this.canvas.addEventListener("webglcontextlost",e=>{e.preventDefault();this.gl=null;this.lost=true;this.mark=null;this.lighten(true)});this.canvas.addEventListener("webglcontextrestored",()=>{this.lost=false;this.gl=this.canvas.getContext("webgl2");this.setup();this.topology()});
      new ResizeObserver(()=>this.resize()).observe(box);this.resize();if(!mini)this.mouse();
      this.loop=this.loop.bind(this);feed.add(this);requestAnimationFrame(this.loop);
    }
    destroy(){this.dead=true;feed.remove(this);this.gl?.getExtension("WEBGL_lose_context")?.loseContext();this.canvas.remove();this.top.remove()}
    visible(){return!this.dead&&!document.hidden&&!(this.mini&&document.querySelector("dialog[open]"))&&this.box.offsetParent!==null&&this.box.clientWidth>8}
    get accelerated(){return!!this.gl}
    profile(){return this.density==="auto"&&!this.gl?PROFILES.low:PROFILES[this.density]}
    setDensity(value){if(!Object.hasOwn(PROFILES,value))return;this.density=value;this.quality=this.profile().ratio;this.share=1;this.strain=this.slow=0;this.resize();if(feed.nodes.length)this.topology();feed.tick()}
    /** Le dessin passe après tout le reste : moins fin, puis moins de points. ``hard`` : tout de suite au plus léger utile. */
    lighten(hard=false){
      this.strain=this.slow=0;if(hard){this.quality=Math.min(this.quality,.5);this.share=Math.max(LEAST,this.share/8)}else if(this.quality>.5)this.quality*=.75;else if(this.share>LEAST)this.share/=2;else return;
      this.resize();if(this.gl&&feed.nodes.length){this.fill();this.changed(false)}
    }
    /** Vrai tant que la carte graphique n'a pas fini l'image d'avant : lui en envoyer d'autres figerait toute la fenêtre. */
    waiting(){
      const gl=this.gl;if(!gl||!this.mark)return false;const ms=performance.now()-this.sent;
      if(gl.getSyncParameter(this.mark,gl.SYNC_STATUS)!==gl.SIGNALED){this.gpu=Math.max(this.gpu,ms);return true}
      gl.deleteSync(this.mark);this.mark=null;this.gpu=ms;
      if(ms>STUCK)this.lighten(true);else if(ms>HEAVY){this.strain+=ms>200?4:1;if(this.strain>=STRAIN)this.lighten()}else if(this.strain>0)this.strain-=.5;
      return false;
    }
    setup(){
      const gl=this.gl,program=([v,f])=>{const p=gl.createProgram();for(const [t,s] of [[gl.VERTEX_SHADER,v],[gl.FRAGMENT_SHADER,f]]){const x=gl.createShader(t);gl.shaderSource(x,s);gl.compileShader(x);gl.attachShader(p,x)}gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p));return p};
      this.points=program(POINTS);this.lines=program(LINES);
      const lay=(p,parts,stride)=>{const vao=gl.createVertexArray(),buffer=gl.createBuffer();gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,buffer);for(const [n,size,off] of parts){const at=gl.getAttribLocation(p,n);gl.enableVertexAttribArray(at);gl.vertexAttribPointer(at,size,gl.FLOAT,false,stride*4,off*4)}return{vao,buffer}};
      this.dots=lay(this.points,[["at",3,0],["color",4,3],["look",2,7]],9);this.wires=lay(this.lines,[["at",3,0],["color",4,3]],7);
      this.swarm=program([CELLS,POINTS[1]]);this.cloud=lay(this.swarm,[["cell",4,0]],4);this.swarmAt=Object.fromEntries(["view","centre","plain","gold","scale","ink","most"].map(k=>[k,gl.getUniformLocation(this.swarm,k)]));
      gl.enable(gl.BLEND);gl.disable(gl.DEPTH_TEST);
    }
    /** Fond clair ou sombre, selon le thème. Le menu reste sombre dans tous les thèmes. */
    skin(){const s=getComputedStyle(this.top),scheme=s.colorScheme;this.tone=!this.mini&&(scheme==="light"||scheme!=="dark"&&!matchMedia("(prefers-color-scheme:dark)").matches)?1:0;this.text=s.color;this.back=s.caretColor}
    resize(){const ratio=Math.min(this.mini?1.5:2,window.devicePixelRatio||1)*this.quality,w=this.box.clientWidth,h=this.box.clientHeight;if(!w||!h)return;this.W=w;this.H=h;this.ratio=ratio;this.canvas.width=Math.round(w*ratio);this.canvas.height=Math.round(h*ratio);const r=Math.min(2,window.devicePixelRatio||1);this.top.width=Math.round(w*r);this.top.height=Math.round(h*r);this.sharp=r;this.last=0}
    // ------------------------------------------------ données
    topology(){const old=this.now,ids=this.ids||[],n=feed.nodes.length,now=new Float32Array(n),was=new Map(ids.map((id,i)=>[id,old[i]]));feed.nodes.forEach((x,i)=>now[i]=was.get(x.id)??0);this.now=now;this.ids=feed.nodes.map(x=>x.id);this.fill();this.dotData=new Float32Array((n+900+MAXFLOW+(this.gl?0:this.cells.data.length/4)+(this.mini?0:Object.keys(feed.grains).length+12)*GRAINS)*9);this.wireData=new Float32Array((feed.links.length+60)*CURVE*14);const flows=new Map();feed.links.forEach(([i,j,kind],at)=>{if(!FLOWS.has(kind)||kind===0&&feed.nodes[j].r!=="calcul")return;const key=feed.nodes[i].id+"\n"+feed.nodes[j].id;flows.set(key,{...(this.flows.get(key)||{phase:dice(key)(),power:0}),at})});this.flows=flows;
      if(this.focus?.id&&!feed.index.has(this.focus.id))this.go(null);this.family();this.xy=new Float32Array(n*4);if(this.wanted&&feed.index.has(this.wanted)){const id=this.wanted;this.wanted="";this.go({id})}else if(this.aimed)this.aim();this.changed(true)}
    /** Les points des neurones sont envoyés une fois à la carte graphique : ensuite, elle les dessine sans travail pour le processeur. */
    fill(){
      this.cells=this.mini?{each:1,total:0,groups:[],data:new Float32Array(0),key:""}:feed.neurons(this.gl?Math.max(500,Math.round(this.profile().cells*this.share)):900,this.density==="max"&&!!this.gl);
      if(this.gl){const gl=this.gl;gl.bindBuffer(gl.ARRAY_BUFFER,this.cloud.buffer);gl.bufferData(gl.ARRAY_BUFFER,this.cells.data,gl.STATIC_DRAW)}
    }
    values(){if(this.cells?.real&&this.cells.key!==feed.cloudKey())this.fill();this.skin();this.changed(false)}
    rows(){this.onrows()}
    pulse(e,now){
      const a=feed.find(e.source),b=feed.find(e.target);for(const n of [a,b])if(n)this.flash.set(n.id,now);
      if(!a||!b||a===b||this.pulses.length>220||this.off.has(a.r)&&this.off.has(b.r))return;
      this.pulses.push({a:a.id,b:b.id,start:now,life:still.matches?.6:.9,size:2.6+Math.min(3.4,Math.log10(1+(e.size||0))*.7),c:e.state==="erreur"?LOST:a.c});
    }
    /** Ce qui reste bien visible quand on regarde l'intérieur d'un élément. */
    family(){const f=this.focus;this.inside=null;if(!f)return;const set=new Set();if(f.region){for(const n of feed.nodes)if(n.r===f.region)set.add(n.i)}else{const root=feed.index.get(f.id);if(!root)return;const add=i=>{set.add(i);feed.nodes[i].kids.forEach(add)};add(root.i);for(const [a,b] of feed.links)if(a===root.i)set.add(b);else if(b===root.i)set.add(a)}this.inside=set}
    // ------------------------------------------------ déplacements
    /** null : tout Atlas. {region} : une région. {id} : un élément. */
    go(f){
      this.wanted="";this.focus=f;this.family();feed.opened=f?.id&&feed.index.has(f.id)?f.id:"";this.aim();this.last=0;this.focused();
    }
    /** Vise ce qu'on regarde, là où il sera : une branche poussée reste au centre, tant que la personne n'a pas déplacé la vue. */
    aim(){
      const f=this.focus,g=this.goal;this.aimed=true;
      if(!f){g.at=[...feed.scene.at];g.dist=Math.max(this.mini?150:140,feed.scene.r*1.95)}
      else if(f.region){const z=feed.zones[f.region]||{to:REGIONS[f.region].at,r:REGIONS[f.region].r};g.at=[...z.to];g.dist=Math.max(60,z.r*3.2)}
      else{const n=feed.index.get(f.id);if(!n?.to)return;g.at=[...n.to];g.dist=clamp(n.R*3.5,17,240)}
    }
    up(){const f=this.focus;if(!f)return false;if(f.region)this.go(null);else{const n=feed.index.get(f.id),p=n&&n.p>=0?feed.nodes[n.p]:null;this.go(p&&p.r===n.r?{id:p.id}:n?{region:n.r}:null)}return true}
    home(){Object.assign(this.goal,{yaw:.1,pitch:.16});this.go(null)}
    zoom(k){this.aimed=false;this.goal.dist=clamp(this.goal.dist*k,9,Math.max(420,feed.scene.r*3.6))}
    mouse(){
      const c=this.top,cam=this.goal,held=new Map();let moved=0,gap=0;c.tabIndex=0;c.setAttribute("role","img");c.setAttribute("aria-label","Activité d'Atlas en 3D. Flèches : tourner. Plus et moins : zoomer. Échap : revenir au niveau précédent. Le champ « Trouver un élément » donne accès à chaque point.");
      const turn=(dx,dy)=>{cam.yaw-=dx*.006;cam.pitch=clamp(cam.pitch+dy*.006,-1.5,1.5)},pan=(dx,dy)=>{this.aimed=false;const far=feed.scene.r*1.4+140,k=this.cam.dist/this.H*.9,{right,upv}=this.axes();for(let i=0;i<3;i++)cam.at[i]=clamp(cam.at[i]-right[i]*dx*k+upv[i]*dy*k,-far,far)};
      c.addEventListener("pointerdown",e=>{c.setPointerCapture(e.pointerId);held.set(e.pointerId,[e.clientX,e.clientY]);moved=0;gap=0;this.turn=false;this.focused()});
      c.addEventListener("pointermove",e=>{
        const p=held.get(e.pointerId);if(!p){const r=c.getBoundingClientRect();this.pointer=[e.clientX-r.left,e.clientY-r.top];return}
        const dx=e.clientX-p[0],dy=e.clientY-p[1];held.set(e.pointerId,[e.clientX,e.clientY]);moved+=Math.abs(dx)+Math.abs(dy);
        if(held.size===2){const [a,b]=[...held.values()],g=Math.hypot(a[0]-b[0],a[1]-b[1]);if(gap)this.zoom(gap/g);gap=g;pan(dx/2,dy/2)}else if(e.buttons&2||e.buttons&4||e.shiftKey)pan(dx,dy);else turn(dx,dy)});
      const end=e=>{const was=held.has(e.pointerId);held.delete(e.pointerId);gap=0;if(was&&moved<5&&e.type==="pointerup"){const r=c.getBoundingClientRect(),n=this.pick(e.clientX-r.left,e.clientY-r.top);this.select(n?n.id:"")}};c.addEventListener("pointerup",end);c.addEventListener("pointercancel",end);
      c.addEventListener("pointerleave",()=>{this.pointer=null;this.hover=null});c.addEventListener("contextmenu",e=>e.preventDefault());
      c.addEventListener("dblclick",e=>{const r=c.getBoundingClientRect(),n=this.pick(e.clientX-r.left,e.clientY-r.top);if(n)this.go({id:n.id});else{const z=this.zone(e.clientX-r.left,e.clientY-r.top);if(z)this.go({region:z})}});
      c.addEventListener("wheel",e=>{e.preventDefault();this.turn=false;this.zoom(Math.exp(clamp(e.deltaY,-120,120)*.0016));if(e.deltaY<0&&this.hover){const n=feed.index.get(this.hover);if(n)for(let i=0;i<3;i++)cam.at[i]=mix(cam.at[i],n.at[i],.16)}this.focused()},{passive:false});
      c.addEventListener("keydown",e=>{const k={ArrowLeft:()=>turn(30,0),ArrowRight:()=>turn(-30,0),ArrowUp:()=>turn(0,30),ArrowDown:()=>turn(0,-30),"+":()=>this.zoom(.85),"=":()=>this.zoom(.85),"-":()=>this.zoom(1.18),Home:()=>this.home(),Enter:()=>feed.selected&&this.go({id:feed.selected})}[e.key];if(e.key==="Escape"&&this.up()){e.preventDefault();e.stopPropagation()}else if(k){e.preventDefault();this.turn=false;k()}});
    }
    select(id){feed.selected=id;feed.detail=null;this.changed(false);feed.tick()}
    pick(x,y){let best=null,far=16;if(!this.xy)return null;for(const n of feed.nodes){const i=n.i*4,s=this.xy[i+3];if(s<=0)continue;const d=Math.hypot(this.xy[i]-x,this.xy[i+1]-y)-Math.min(10,s*.35);if(d<far){far=d;best=n}}return best}
    zone(x,y){let best=null,far=110;for(const [k,z] of Object.entries(feed.zones)){const p=this.project(z.at);if(p){const d=Math.hypot(p[0]-x,p[1]-y);if(d<far){far=d;best=k}}}return best}
    // ------------------------------------------------ caméra
    axes(){const {yaw,pitch}=this.cam,cy=Math.cos(yaw),sy=Math.sin(yaw),cp=Math.cos(pitch),sp=Math.sin(pitch);return{back:[sy*cp,sp,cy*cp],right:[cy,0,-sy],upv:[-sy*sp,cp,-cy*sp]}}
    matrix(){const {back,right,upv}=this.axes(),c=this.cam,e=[0,1,2].map(i=>c.at[i]+back[i]*c.dist),f=1/Math.tan(.42),ar=this.W/this.H,west=this.W>700?this.inset||0:0,east=this.W>700?this.insetRight||0:0,side=west-east,room=(this.W-west-east)/this.H,k=room<1.15?f*room/1.15:f,near=1,far=2400,A=(far+near)/(near-far),B=2*far*near/(near-far),d=v=>-(v[0]*e[0]+v[1]*e[1]+v[2]*e[2]);this.eye=e;
      const X=k/ar,Y=k;const m=this.m=new Float32Array([right[0]*X,upv[0]*Y,back[0]*A,-back[0],right[1]*X,upv[1]*Y,back[1]*A,-back[1],right[2]*X,upv[2]*Y,back[2]*A,-back[2],d(right)*X,d(upv)*Y,d(back)*A+B,-d(back)]);
      // Les cadres posés sur les côtés ne cachent rien : le dessin se centre dans la place qui reste.
      if(side)for(let i=0;i<16;i+=4)m[i]+=side/this.W*m[i+3];return m}
    project(p){const m=this.m;if(!m)return null;const w=m[3]*p[0]+m[7]*p[1]+m[11]*p[2]+m[15];if(w<1)return null;return[(1+(m[0]*p[0]+m[4]*p[1]+m[8]*p[2]+m[12])/w)*this.W/2,(1-(m[1]*p[0]+m[5]*p[1]+m[9]*p[2]+m[13])/w)*this.H/2,w]}
    // ------------------------------------------------ une image
    loop(ms){
      if(this.dead)return;requestAnimationFrame(this.loop);if(!this.visible()){this.hid=true;return}if(this.lost)return;
      if(this.hid){this.hid=false;if(this.mark){this.gl?.deleteSync(this.mark);this.mark=null}}if(this.waiting())return;          // cachée, la durée ne veut rien dire
      const now=ms/1000;feed.release(now);feed.drift(now);
      // Le PC passe avant : moins d'images quand la carte graphique travaille déjà pour l'IA, ou quand rien ne bouge.
      const gpu=feed.index.get("gpu:0"),hot=gpu&&feed.a[gpu.i]>=90,c=this.cam,g=this.goal,moving=Math.abs(c.dist-g.dist)>.05||Math.abs(c.yaw-g.yaw)+Math.abs(c.pitch-g.pitch)>.0008||this.pulses.length||feed.moving||c.at.some((v,i)=>Math.abs(v-g.at[i])>.02);
      const rate=this.mini?(hot?5:10):Math.min(this.profile().fps,this.gl?60:15,hot?12:moving||this.turn?this.profile().fps:this.flowing?Math.min(20,this.profile().fps):12);if(ms-this.last<1000/rate-4)return;const step=Math.min(.12,(ms-(this.last||ms))/1000);this.last=ms;const start=performance.now();
      if(this.turn&&!still.matches){this.sway=(this.sway||0)+step*(this.mini?.22:.12);g.yaw+=Math.cos(this.sway)*step*(this.mini?.14:.1)}const ease=still.matches?1:1-Math.exp(-step*6);c.yaw=mix(c.yaw,g.yaw,ease);c.pitch=mix(c.pitch,g.pitch,ease);c.dist=mix(c.dist,g.dist,ease);for(let i=0;i<3;i++)c.at[i]=mix(c.at[i],g.at[i],ease);
      const m=this.matrix();this.build(now,step);if(this.gl)this.paint(m);else this.sketch();if(!this.mini)this.words();
      const took=performance.now()-start;this.spent=this.spent*.95+took*.05;if(step>0)this.fps=Math.round(1/step);
      // Machine lente : une image moins fine plutôt qu'un affichage saccadé.
      if(took>18)this.slow++;else if(this.slow>0)this.slow-=.5;if(this.slow>25)this.lighten();
    }
    /** Part visible d'un élément : son niveau de détail dépend de la distance et de ce qu'on regarde. */
    detail(n,w){let v=n.z===0?1:n.z===1?mix(.62,1,clamp((230-w)/110,0,1)):mix(this.mini?.2:.42,1,clamp((95-w)/45,0,1));if(this.inside)v*=this.inside.has(n.i)?1.15:.16;return this.off.has(n.r)?0:v}
    build(now,step){
      const {nodes,links,a,s,w,l}=feed,tone=this.tone,d=this.dotData,q=this.xy;if(!d||!nodes.length||a.length!==nodes.length){this.count=this.wireCount=0;return}
      const lit=this.lit=this.lit?.length===nodes.length?this.lit:new Float32Array(nodes.length),glow=1-Math.exp(-step*4);let k=0;const big=this.mini?1.7:1;
      const put=(p,c,alpha,size,kind)=>{const i=k++*9;d[i]=p[0];d[i+1]=p[1];d[i+2]=p[2];d[i+3]=c[0];d[i+4]=c[1];d[i+5]=c[2];d[i+6]=alpha;d[i+7]=size;d[i+8]=kind};
      for(const n of nodes){
        const i=n.i,p=this.project(n.at);if(!p){q[i*4+3]=0;lit[i]=0;continue}
        const v=this.detail(n,p[2]),known=a[i]>=0,target=known?a[i]/100:0;this.now[i]+=(target-this.now[i])*glow;const act=this.now[i],off=s[i]==="h",hit=this.flash.get(n.id),fresh=hit?Math.max(0,1-(now-hit)/.7):0;
        // Luminosité, taille et battement viennent de la mesure ; un échange réel ajoute un bref éclat.
        const beat=still.matches?0:act*.16*Math.sin(now*(1.5+act*6)+i),bright=(off?.24:known?.42+.62*Math.sqrt(act):.5)+fresh*.5,size=(1.7+w[i]/100*5)*(1+act*.4+beat+fresh*.35)*big*(n.z===2?.85:1);
        const fresh24=!off&&young(n),pulse=fresh24&&!still.matches?.5+.5*Math.sin(now*2.4):.6,faint=feed.pale.has(i)?.7:1;
        lit[i]=v*(off?.35:.4+.6*Math.max(Math.sqrt(act),fresh));q[i*4]=p[0];q[i*4+1]=p[1];q[i*4+2]=p[2];q[i*4+3]=v>.03?size*this.H/p[2]*1.2:0;
        if(v>.03)put(n.at,(off?ASLEEP:fresh24?BORN:n.c)[tone],Math.min(1.25,(fresh24?.45+.75*pulse:bright)*faint*v),size*3.4,known||off?0:1);
      }
      // Un point par neurone des réseaux créés par Atlas. Ceux qui clignotent sont nés depuis moins de 24 heures. Leur activité n'est pas mesurable : leur éclat ne dit que leur âge.
      const spot=[0,0,0],blink=still.matches?1:.55+.45*Math.sin(now*2.4);
      for(const g of this.cells.groups){const n=g.n,v=g.v=q[n.i*4+3]?this.detail(n,q[n.i*4+2]):0;g.off=s[n.i]==="h"&&!g.tried;g.gold=young(n)?[...BORN[tone],blink*v]:[...n.c[tone],.6*v];g.plain=[...(g.off?ASLEEP:n.c)[tone],(g.off?.35:g.grains?.9:.6)*v];if(g.grains){const [all,done]=feed.grains[n.i]||[1,1];g.lit=Math.round(g.shown*done/all);g.pale=[...g.plain.slice(0,3),(g.off?.35:.5)*v]}if(this.gl||v<.05)continue;
        for(let e=g.start;e<g.start+g.shown;e++){const o=this.cells.data,born=o[e*4+3]>.5,c=born?g.gold:g.plain;for(let j=0;j<3;j++)spot[j]=n.at[j]+o[e*4+j];put(spot,c,c[3],born&&young(n)?.75:.5,4)}}
      // Ce qui se compte par milliers : l'index, et les branches des autres PC. Un point brillant est indexé, un point pâle ne l'est pas encore.
      if(!this.mini)for(const [i,[total,done]] of Object.entries(feed.grains)){const n=nodes[i],w=q[i*4+2],v=q[i*4+3]?this.detail(n,w):0;if(v<.05||this.cells.real)continue;const shown=Math.min(GRAINS,total),full=Math.round(shown*done/total),r=1.8+.24*Math.sqrt(shown),off=s[i]==="h";for(let j=0;j<shown;j++){const y=1-2*(j+.5)/shown,z=Math.sqrt(1-y*y),t=j*2.39996;spot[0]=n.at[0]+r*z*Math.cos(t);spot[1]=n.at[1]+r*y;spot[2]=n.at[2]+r*z*Math.sin(t);put(spot,(off?ASLEEP:n.c)[tone],(off?.35:j<full?.95:.2)*v,.52,4)}}
      // Anneau épais : orange, ça attend ; rouge, c'est bloqué. La raison est dans la fiche.
      const ring=still.matches?1:.75+.25*Math.sin(now*3);for(const [i,colour] of Object.entries(feed.halo)){const n=nodes[i];if(n&&q[i*4+3])put(n.at,HALO[colour][tone],ring*(this.inside&&!this.inside.has(n.i)?.4:1),(6+w[i]/100*6)*1.8*big,5)}
      const steps=this.steps=feed.route.filter(x=>x.at<=now).map(x=>({at:x.at,n:feed.find(x.id)})).filter(x=>x.n&&q[x.n.i*4+3]);for(const x of steps){const pop=Math.max(0,1-(now-x.at)/.8);put(x.n.at,CHOSEN[tone],.55+.45*pop,(4+w[x.n.i]/100*7)*(2+pop*1.6)*big,2);put(x.n.at,x.n.c[tone],1,(2.4+w[x.n.i]/100*5)*3.6*big,0)}
      const base=k;
      const chosen=feed.index.get(feed.selected);if(chosen)put(chosen.at,CHOSEN[tone],.9,(5+w[chosen.i]/100*9)*2.2,2);
      const t=[0,0,0];this.pulses=this.pulses.filter(x=>now-x.start<x.life);
      for(const x of this.pulses){const A=feed.index.get(x.a),B=feed.index.get(x.b);if(!A||!B)continue;const u=clamp((now-x.start)/x.life,0,1),e=u*u*(3-2*u);for(let j=0;j<3&&k<base+390;j++){const z=e-j*.045;if(z<0)continue;put(bend(A.at,B.at,z,t),x.c[tone],(1-j*.32)*Math.sin(Math.PI*clamp(u,.08,.95)),x.size*big*2.1*(1-j*.2),3)}}
      this.flowing=0;const start=k;
      // Boules de transfert : une liaison qui travaille en montre d'autant plus, et plus vite, que la mesure est haute. Sans mesure, ou à zéro, aucune.
      for(const x of this.flows.values()){
        const [i,j]=links[x.at],level=l[x.at]>0?.25+.75*Math.sqrt(Math.min(100,l[x.at])/100):0;x.power+=(level-x.power)*glow;if(x.power<.02)continue;
        const A=nodes[i],B=nodes[j];if(!q[i*4+3]||!q[j*4+3])continue;const da=this.detail(A,q[i*4+2]),db=this.detail(B,q[j*4+2]),seen=da&&db?(this.inside?Math.max:Math.min)(da,db):0;if(seen<.1)continue;
        // Plus petites sur une liaison courte et de près : elles ne cachent ni les cœurs ni les moteurs.
        const fit=clamp(Math.hypot(A.at[0]-B.at[0],A.at[1]-B.at[1],A.at[2]-B.at[2])/30,.4,1)*clamp(q[i*4+2]/110,.4,1);
        this.flowing++;if(!still.matches)x.phase=(x.phase+step*(.16+.4*x.power))%1;
        for(let n=0;n<BALLS&&k<start+MAXFLOW;n++){const shown=clamp(x.power*BALLS-n,0,1);if(shown<=0)break;const u=(x.phase+n/BALLS)%1,back=n%2;put(bend(A.at,B.at,back?1-u:u,t),(back?B:A).c[tone],Math.min(1,shown*seen*Math.sin(Math.PI*clamp(u,.06,.94))*1.5),(2.6+1.6*x.power)*fit*big*2.1,3)}
      }
      this.count=k;
      // Liens : leur éclat suit celui de leurs deux bouts. De loin, ceux des petits éléments s'effacent.
      const W=this.wireData,P=this.points3||(this.points3=[[0,0,0],[0,0,0]]);let o=0;
      const wire=(A,B,alpha,tint,run)=>{const from=tint||A.c[tone],to=tint||B.c[tone];let [p0,p1]=P;bend(A.at,B.at,0,p0);for(let j=1;j<=CURVE;j++){bend(A.at,B.at,j/CURVE,p1);const t0=(j-1)/CURVE,t1=j/CURVE;for(const [p,u] of [[p0,t0],[p1,t1]]){W[o++]=p[0];W[o++]=p[1];W[o++]=p[2];W[o++]=mix(from[0],to[0],u);W[o++]=mix(from[1],to[1],u);W[o++]=mix(from[2],to[2],u);W[o++]=run?alpha*(.3+.7*Math.max(0,Math.sin((u*3-(still.matches?0:now*.7))*6.283))):alpha}[p0,p1]=[p1,p0]}};
      const pick=feed.selected&&chosen?chosen.i:-1;
      links.forEach(([i,j,kind],n)=>{const x=lit[i],y=lit[j];if(!x||!y)return;const near=i===pick||j===pick,A=nodes[i],B=nodes[j],small=Math.max(A.z,B.z);let v=Math.min(x,y)*(kind===8||kind===3?.3:small===2?.42:.75);if(l[n]>0)v+=l[n]/100*.3*Math.min(1,x+y);if(near)v=Math.max(v,.75);if(kind===9)v=Math.max(v,.8*Math.min(1,this.detail(A,q[i*4+2])));if(kind===12&&v)v=.95;if(v>.02)wire(A,B,Math.min(.95,v),kind===9?BORN[tone]:kind===12?REGIONS.routes.c[tone]:null,kind===12)});
      for(let i=1;i<steps.length;i++)if(steps[i].n!==steps[i-1].n)wire(steps[i-1].n,steps[i].n,.95,CHOSEN[tone]);         // le chemin de la réponse
      this.wireCount=o/7;
    }
    paint(m){
      const gl=this.gl;gl.viewport(0,0,this.canvas.width,this.canvas.height);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT);if(!this.count)return;
      // Fond sombre : les lumières s'ajoutent. Fond clair : les couleurs se posent comme de l'encre.
      gl.blendFuncSeparate(gl.ONE,this.tone?gl.ONE_MINUS_SRC_ALPHA:gl.ONE_MINUS_SRC_COLOR,gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
      const draw=(p,o,data,n,floats,mode)=>{if(!n)return;gl.useProgram(p);gl.bindVertexArray(o.vao);gl.bindBuffer(gl.ARRAY_BUFFER,o.buffer);gl.bufferData(gl.ARRAY_BUFFER,data.subarray(0,n*floats),gl.DYNAMIC_DRAW);gl.uniformMatrix4fv(gl.getUniformLocation(p,"view"),false,m);const s=gl.getUniformLocation(p,"scale");if(s)gl.uniform1f(s,this.canvas.height*1.1);gl.uniform1f(gl.getUniformLocation(p,"ink"),this.tone);gl.drawArrays(mode,0,n)};
      draw(this.lines,this.wires,this.wireData,this.wireCount,7,gl.LINES);this.swarming(m);draw(this.points,this.dots,this.dotData,this.count,9,gl.POINTS);
      this.mark=gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE,0);this.sent=performance.now();gl.flush();
    }
    swarming(m){
      const gl=this.gl,u=this.swarmAt,groups=this.cells.groups.filter(g=>g.v>=.05);if(!groups.length)return;
      gl.useProgram(this.swarm);gl.bindVertexArray(this.cloud.vao);gl.uniformMatrix4fv(u.view,false,m);gl.uniform1f(u.scale,this.canvas.height*1.1);gl.uniform1f(u.ink,this.tone);
      for(const g of groups){gl.uniform3fv(u.centre,g.n.at);gl.uniform1f(u.most,clamp(Math.sqrt(4e7/g.shown),4,170));          // de tout près, des milliers de gros points l'un sur l'autre bloqueraient la carte
        gl.uniform4fv(u.plain,g.plain);gl.uniform4fv(u.gold,g.gold);const lit=g.grains?g.lit:g.shown;if(lit)gl.drawArrays(gl.POINTS,g.start,lit);if(lit<g.shown){gl.uniform4fv(u.plain,g.pale);gl.drawArrays(gl.POINTS,g.start+lit,g.shown-lit)}}
    }
    /** Sans WebGL : le même dessin, plus simple, par le processeur. */
    sketch(){
      const x=this.flat;if(!x)return;x.setTransform(this.ratio,0,0,this.ratio,0,0);x.clearRect(0,0,this.W,this.H);x.globalCompositeOperation=this.tone?"source-over":"lighter";
      const W=this.wireData,D=this.dotData,at=i=>this.project([i[0],i[1],i[2]]),step=CURVE*2;
      for(let i=0;i<this.wireCount;i+=step){const a=at(W.subarray(i*7,i*7+3)),e=(i+step-1)*7,b=at(W.subarray(e,e+3));if(!a||!b)continue;x.globalAlpha=W[i*7+6];x.strokeStyle=css([...W.subarray(i*7+3,i*7+6)]);x.beginPath();x.moveTo(a[0],a[1]);x.lineTo(b[0],b[1]);x.stroke()}
      for(let i=0;i<this.count;i++){const v=D.subarray(i*9,i*9+9),p=at(v);if(!p)continue;const r=Math.max(.8,v[7]*this.H*1.1/p[2]*.15);x.globalAlpha=Math.min(1,v[6]);x.fillStyle=x.strokeStyle=css([...v.subarray(3,6)]);x.beginPath();x.arc(p[0],p[1],v[8]===2||v[8]===5?r*2.4:r,0,7);if(v[8]===1||v[8]===2||v[8]===5)x.stroke();else x.fill()}
      x.globalAlpha=1;x.globalCompositeOperation="source-over";
    }
    /** Noms : les régions de loin, les éléments de près. Jamais deux l'un sur l'autre. */
    words(){
      const x=this.top.getContext("2d");x.setTransform(this.sharp,0,0,this.sharp,0,0);x.clearRect(0,0,this.W,this.H);const taken=[],free=(a,b,w,h)=>!taken.some(t=>a<t[0]+t[2]&&a+w>t[0]&&b<t[1]+t[3]&&b+h>t[1])&&taken.push([a,b,w,h]);x.textBaseline="middle";
      if(this.pointer){const n=this.pick(...this.pointer);this.hover=n?.id||null;this.top.classList.toggle("nl-point",!!n)}
      const tag=(n,strong,tint)=>{const i=n.i*4,s=this.xy[i+3];if(s<=0)return;const name=n.n.length>34?n.n.slice(0,33)+"…":n.n;x.font=(strong?"600 ":"")+"12px system-ui,sans-serif";const w=x.measureText(name).width,a=clamp(this.xy[i]+Math.min(14,s*.3)+6,4,this.W-w-8),b=this.xy[i+1];if(!free(a-3,b-8,w+6,16)&&!strong)return;x.globalAlpha=.75;x.fillStyle=this.back;x.fillRect(a-3,b-8,w+6,16);x.globalAlpha=1;x.fillStyle=tint?css(tint):this.text;x.fillText(name,a,b)};
      for(const id of [feed.selected,this.hover]){const n=feed.index.get(id);if(n)tag(n,true)}
      const d=this.cam.dist;
      const west=this.W>700?this.inset||0:0,east=this.W>700?this.insetRight||0:0;if(d>105)for(const [k,{at,r:wide}] of Object.entries(feed.zones)){const z=REGIONS[k];
        if(this.off.has(k)||this.focus?.region&&this.focus.region!==k)continue;const p=this.project(at);if(!p)continue;const cx=this.W/2,left=p[0]<cx-20,R=wide*this.H*1.12/p[2],dy=p[1]<this.H/2?-1:1;x.font="600 13px system-ui,sans-serif";const w=x.measureText(z.name).width;
        let a=clamp(p[0]-w/2+(k==="coeur"?0:left?-R*.25:R*.25),west+10,Math.max(west+10,this.W-east-w-10)),b=k==="coeur"?p[1]-R*.98:clamp(p[1]+dy*R*.8,16,this.H-16);if(!free(a-6,b-10,w+12,20)){b=clamp(p[1]-dy*R*.8,16,this.H-16);if(!free(a-6,b-10,w+12,20))continue}
        const tint=css(z.c[this.tone]);x.strokeStyle=tint;x.globalAlpha=.5;x.beginPath();x.moveTo(a+w/2,b+(b<p[1]?9:-9));x.lineTo(mix(a+w/2,p[0],.45),mix(b,p[1],.45));x.stroke();x.globalAlpha=.75;x.fillStyle=this.back;x.fillRect(a-6,b-10,w+12,20);x.globalAlpha=1;x.fillStyle=tint;x.fillText(z.name,a,b)}
      // Les derniers nés gardent leur nom, même de loin.
      if(!this.focus||this.focus.region==="coeur")for(const b of (feed.births?.rows||[]).slice(0,d>105?4:12)){const n=feed.index.get(b.id);if(n&&young(n)&&!this.off.has(n.r))tag(n,false,BORN[this.tone])}
      const max=d>140?0:46,rows=[];for(const n of feed.nodes){const i=n.i*4;if(this.xy[i+3]<=0||this.inside&&!this.inside.has(n.i))continue;const w=this.xy[i+2];if(w<(n.z===0?135:n.z===1?80:38)&&this.xy[i]>0&&this.xy[i]<this.W&&this.xy[i+1]>0&&this.xy[i+1]<this.H)rows.push([w+n.z*25-this.now[n.i]*30,n])}
      rows.sort((a,b)=>a[0]-b[0]);for(const [,n] of rows.slice(0,max))tag(n,false);
    }
  }

  // ---------------------------------------------------------------- l'écran complet : vue, fiche, analyseur
  function mount(root,{separate=null,close=null,devices=null,help=null}={}){
    root.classList.add("nl");let view,playing=true,flow="",state="",frozen=null,known=0;
    const head=make("header","nl-head"),title=make("strong","","ATLAS"),live=make("span","nl-live"),crumbs=make("nav","nl-crumbs"),tools=make("div","nl-tools"),stage=make("div","nl-stage"),side=make("aside","nl-side"),bar=make("div","nl-bar"),table=make("section","nl-events"),note=make("p","nl-note");
    crumbs.setAttribute("aria-label","Niveau d'exploration");live.setAttribute("role","status");
    const button=(text,tip,act,cls="")=>{const b=make("button",cls,text);b.type="button";b.title=tip;b.onclick=act;return b};
    const find=make("input");find.type="search";find.placeholder="Trouver un élément";find.setAttribute("aria-label","Trouver un élément");find.title="Tape un nom : cœur, note, skill, agent… puis Entrée pour y aller. Un skill qui n'est pas dessiné est retrouvé aussi";const list=make("datalist");list.id="nl-names-"+Math.random().toString(36).slice(2,8);find.setAttribute("list",list.id);
    const seek=()=>{const t=find.value.trim().toLowerCase();if(!t)return;const n=feed.nodes.find(n=>n.n.toLowerCase()===t)||feed.nodes.find(n=>n.n.toLowerCase().includes(t))||feed.nodes.find(n=>n.k.toLowerCase().includes(t));if(n){view.select(n.id);view.go({id:n.id});find.value=""}else ask(t)};
    // Un skill ou un agent qui n'est pas dessiné : Atlas le retrouve et le dessine.
    const ask=async t=>{let id="";try{id=(await feed.get("/api/neural/find?"+new URLSearchParams({q:t}))).id}catch{}if(find.value.trim().toLowerCase()!==t)return;if(!id){find.classList.add("nl-none");return}find.value="";view.wanted=id;view.select(id)};find.oninput=()=>{find.classList.remove("nl-none");if(feed.nodes.some(n=>n.n===find.value))seek()};find.onkeydown=e=>{if(e.key==="Enter")seek()};
    const spin=button("Rotation","Tourne lentement autour d'Atlas",()=>{view.turn=!view.turn;draw()});
    const qualityLabel=make("label","nl-quality","Qualité "),qualitySelect=make("select");qualitySelect.setAttribute("aria-label","Qualité de la 3D");qualitySelect.append(...Object.entries({low:"Basse",medium:"Moyenne",high:"Haute",max:"Maximale",auto:"Auto"}).map(([k,v])=>new Option(v,k)));qualitySelect.value=chosenQuality();qualitySelect.onchange=()=>{const neural=qualitySelect.value;document.documentElement.dataset.neural=neural;view.setDensity(neural);fetch("/api/interface",{method:"POST",headers:{"Content-Type":"application/json","X-Local-Token":feed.token},body:JSON.stringify({neural})}).catch(()=>{})};qualityLabel.append(qualitySelect);qualityLabel.title="« Maximale » montre un point pour chaque neurone créé par Atlas et pour chaque élément de sa mémoire, lexique compris, et tous ses essais en vert. Les autres réglages en montrent une partie, pour aller plus vite. Ton choix est gardé. Si la carte graphique peine, Atlas allège le dessin tout seul, et l'écrit dessous";
    tools.append(find,list,spin,qualityLabel,button("Vue d'ensemble","Revient à tout Atlas",()=>view.home()));if(devices)tools.append(button("Appareils","Tes appareils un par un, et ce qui travaille",devices));if(separate)tools.append(button("Fenêtre séparée","Ouvre cette vue dans sa propre fenêtre, à côté d'Atlas",separate,"nl-main"));if(help)tools.append(help);if(close){const b=button("×","Fermer",close,"nl-close");b.setAttribute("aria-label","Fermer");tools.append(b)}
    head.append(title,make("span","nl-title","Neural Live · activité interne"),live,crumbs,tools);
    const play=button("❚❚","Met l'affichage en pause. Atlas, lui, continue",()=>{playing=!playing;frozen=playing?null:feed.events.slice();play.textContent=playing?"❚❚":"▶";play.title=playing?"Met l'affichage en pause. Atlas, lui, continue":"Reprend l'affichage en direct";play.setAttribute("aria-label",play.title);rows()},"nl-play");play.setAttribute("aria-label",play.title);
    const legend=make("div","nl-legend"),counts=make("span","nl-counts"),cost=make("span","nl-cost");
    for(const [k,z] of Object.entries(REGIONS)){const b=button("","Affiche ou cache cette région. Double-clic : y entrer",()=>{view.off.has(k)?view.off.delete(k):view.off.add(k);b.setAttribute("aria-pressed",!view.off.has(k))});b.setAttribute("aria-pressed","true");const dot=make("i");dot.style.background=`light-dark(${css(z.c[1])},${css(z.c[0])})`;b.append(dot,z.name);b.ondblclick=()=>{view.off.delete(k);b.setAttribute("aria-pressed","true");view.go({region:k})};legend.append(b)}
    for(const [k,text,tip] of [["o","Attend","Anneau orange : ce travail attend son tour, de la mémoire ou ta réponse. Clique l'élément pour lire pourquoi"],["r","Bloqué","Anneau rouge : ce travail est arrêté par un problème. Clique l'élément pour lire lequel"]]){const x=make("span","nl-state-key"),dot=make("i");dot.style.color=`light-dark(${css(HALO[k][1])},${css(HALO[k][0])})`;x.title=tip;x.append(dot,text);legend.append(x)}
    bar.append(play,legend,counts,cost);
    // Les neurones créés par Atlas, en toutes lettres : combien, lesquels, depuis quand. Un clic y emmène.
    const births=make("section","nl-births"),sum=button("","",()=>{open=!open;if(open)alone("births");news()},"nl-births-head"),more=make("div","nl-births-body");let open=innerWidth>1000&&innerHeight>640&&(innerWidth>1450||saved("resources","closed")!=="open"),told="";births.setAttribute("aria-label","Neurones créés par Atlas");let hidden=saved("births","shown")==="hidden";const toggleBirth=button("Neurones","Afficher ou masquer la fenêtre des nouveaux neurones",()=>{hidden=!hidden;save("births",hidden?"hidden":"shown");told="";news()},"nl-main");qualityLabel.after(toggleBirth);const cross=button("×","Masquer les nouveaux neurones",()=>{hidden=true;save("births","hidden");told="";news()},"nl-panel-close");cross.setAttribute("aria-label","Masquer les nouveaux neurones");births.append(sum,cross,more);births.hidden=true;stage.append(note,births);
    const resource=make("section","nl-births nl-resources"),resourceHead=button("▸ Ressources","Ouvrir les ressources mesurées",()=>{resourceOpen=!resourceOpen;if(resourceOpen)alone("resources");save("resources",resourceOpen?"open":"closed");resourceKey="";resourceNews()},"nl-births-head"),resourceBody=make("div","nl-births-body");let resourceOpen=saved("resources","closed")==="open",resourceKey="";resource.append(resourceHead,resourceBody);stage.append(resource);
    // Fenêtre étroite : un seul cadre ouvert à la fois, sinon le dessin n'a plus de place.
    function alone(kept){if(stage.clientWidth>1100)return;if(kept==="births"){if(resourceOpen){resourceOpen=false;resourceKey="";resourceNews()}}else if(open){open=false;news()}}
    /** Un bloc par PC : son nom, son état, ses mesures. Un clic mène à sa 3D. */
    function resourceNews(){
      const data=feed.error?[]:feed.resources||[],mine=data.filter(d=>!d.id.startsWith("dev:")),others=data.filter(d=>d.id.startsWith("dev:")).sort((a,b)=>(feed.index.get(b.id)?.r==="pcs")-(feed.index.get(a.id)?.r==="pcs"));
      // La première fois qu'un autre PC est là, le cadre s'ouvre tout seul. Ensuite, le choix de la personne est gardé.
      if(others.some(d=>d.state!=="Hors ligne"&&feed.index.get(d.id)?.r==="pcs")&&!saved("pc-seen","")){save("pc-seen","1");resourceOpen=true;save("resources","open");alone("resources")}
      const on=others.filter(d=>d.state!=="Hors ligne").length;resourceHead.textContent=(resourceOpen?"▾ ":"▸ ")+"Ressources"+(others.length?` · ${on+1} en ligne`:"");resourceHead.setAttribute("aria-expanded",resourceOpen);resourceBody.hidden=!resourceOpen;if(view)view.insetRight=resourceOpen&&innerWidth>1000?resource.offsetWidth+16:0;if(!resourceOpen)return;const key=JSON.stringify(data);if(key===resourceKey)return;resourceKey=key;
      const block=(id,name,state,bars,go,why)=>{const box=button("","Aller à sa 3D",go,"nl-resource-row nl-is-"+state),head=make("span","nl-resource-name");box.dataset.id=id;head.append(make("b","",name),make("small","",{a:"Au travail",v:"En ligne",h:"Éteint"}[state]));box.append(head);if(state!=="h")for(const [k,v] of bars){const line=make("span","nl-meter"),track=make("i"),fill=make("b");fill.style.width=(v==null?0:clamp(v,0,100))+"%";track.append(fill);line.append(make("span","",k),track,make("strong","",v==null?"–":Math.round(v)+" %"));box.append(line)}if(why)box.append(make("span","nl-why","3D vide. "+why));return box};
      const items=mine.length?[block("pc","Ce PC","a",mine.flatMap(d=>d.bars.filter(([k])=>k!=="VRAM"||d.id.startsWith("vram:")).map(([k,v])=>[k,v])),()=>{view.select("");view.home()})]:[];
      for(const d of others)items.push(block(d.id,d.name,d.state==="Hors ligne"?"h":d.state==="Actif"?"a":"v",d.bars.filter(([k,v])=>v!=null),()=>{const n=feed.index.get(d.id);if(!n)return;view.off.delete(n.r);view.select(d.id);view.go({id:d.id})},d.why));
      const focus=resourceBody.contains(document.activeElement)?document.activeElement.dataset.id:null;resourceBody.replaceChildren(...(items.length?items:[make("p","","Mesures indisponibles")]));if(focus)[...resourceBody.children].find(x=>x.dataset.id===focus)?.focus();
    }
    function news(){
      const b=feed.births;births.hidden=hidden;toggleBirth.setAttribute("aria-pressed",!hidden);if(hidden){if(view)view.inset=0;return;}
      // Pas de chiffres : le cadre s'ouvre quand même, et dit pourquoi. Un bouton qui ne fait rien n'aide personne.
      if(!b?.ready){const why=feed.error||b?.why||"Atlas lit ses réseaux…",key="?"+open+why;if(key===told)return;told=key;sum.textContent=(open?"▾ ":"▸ ")+"Neurones : pas encore lus";sum.title=why;sum.setAttribute("aria-expanded",open);births.classList.remove("nl-new");more.hidden=!open;more.replaceChildren(make("p","",why));if(view)view.inset=open?births.offsetWidth+births.offsetLeft:0;return}
      const rows=b.rows.filter(young),fresh=rows.reduce((t,r)=>t+r.fresh,0);
      const key=JSON.stringify([open,b.why,b.active,b.making,b.nets,b.neurons,b.links,rows.map(r=>[r.id,ago(r.born)]),view?.cells?.each]);if(key===told)return;told=key;
      sum.textContent=(open?"▾ ":"▸ ")+(fresh?plural(fresh,"nouveau neurone","nouveaux neurones"):b.nets?"Aucun nouveau neurone":"Aucun réseau créé");sum.title=open?"Replier":"Voir les réseaux créés par Atlas";sum.setAttribute("aria-expanded",open);births.classList.toggle("nl-new",fresh>0);more.hidden=!open;
      const lines=[b.nets?`${plural(b.nets,"réseau en service","réseaux en service")}, ${plural(b.neurons,"neurone","neurones")}${b.links?`, ${plural(b.links,"liaison","liaisons")} entre eux`:""}.${fresh?" Ceux qui clignotent sont nés depuis moins de 24 heures.":" Rien n'est né depuis 24 heures."}`:"Aucun réseau n'est encore en service."];
      if(b.why)lines.push("Derniers chiffres connus. "+b.why);
      if(!b.active)lines.push("L'intelligence évolutive est éteinte : aucun neurone ne peut naître. Allume-la dans « Laboratoire IA ».");else if(b.making)lines.push("Atlas en crée ou en agrandit un en ce moment.");else if(!b.nets)lines.push("Atlas crée les premiers quand le PC est disponible.");
      if(view?.cells?.each>1)lines.push(`Un petit point représente ${view.cells.each} neurones.${view.density==="max"||!view.accelerated?"":" La qualité « Maximale » les montre un par un."}`);
      const focus=more.contains(document.activeElement)?document.activeElement.dataset.id:null;
      more.replaceChildren(...lines.map(t=>make("p","",t)),...rows.slice(0,6).map(r=>{const x=button("",r.name+" : aller à ce réseau",()=>{view.off.delete("coeur");view.select(r.id);view.go({id:r.id})},"nl-birth");x.dataset.id=r.id;x.append(make("b","",r.name),make("span","",`${r.grown?"+"+plural(r.fresh,"neurone","neurones"):plural(r.fresh,"neurone","neurones")}${r.score==null?"":` · examen ${Math.round(r.score*100)} %`} · ${ago(r.born)}`));return x}));
      if(b.nets){const all=button(rows.length>6?`Les voir tous (${rows.length})`:"Voir les réseaux d'Atlas","Zoome sur le cœur doré d'Atlas",()=>{view.off.delete("coeur");view.go({region:"coeur"})});all.dataset.id="all";more.append(all)}
      if(view)view.inset=open?births.offsetWidth+births.offsetLeft:0;
      if(focus)[...more.querySelectorAll("button")].find(x=>x.dataset.id===focus)?.focus();
    }
    const top=make("div","nl-events-head"),choose=(label,all,options,set)=>{const l=make("label","",label),s=make("select");s.append(new Option(all,""),...Object.entries(options).map(([k,v])=>new Option(v,k)));s.onchange=()=>{set(s.value);rows()};l.append(s);return l};
    top.append(make("strong","","Événements et paquets"),choose("Flux ","Tous",TYPES,v=>flow=v),choose("État ","Tous",STATES,v=>state=v),make("span","nl-hint","·· = octet privé masqué. Clique une ligne pour voir d'où elle vient."));
    const wrap=make("div","nl-scroll"),grid=make("table"),thead=make("thead"),tr=make("tr"),body=make("tbody");for(const h of ["Heure","De","Vers","Type","Ce qui se passe","État","Taille","Durée","Données (hexadécimal)"])tr.append(make("th","",h));thead.append(tr);grid.append(thead,body);wrap.append(grid);table.append(top,wrap);
    root.append(head,stage,side,bar,table);
    view=new View(stage,{changed,rows,focused:draw});
    const name=id=>{const n=feed.find(id);return n?n.n:id.startsWith("note:")?"Note "+id.slice(5):id.replace(/^\w+:/,"")};
    function rows(){
      if(!view?.visible()&&known)return;const source=(frozen||feed.events).filter(e=>(!flow||e.type===flow)&&(!state||e.state===state)).slice(-60).reverse(),have=new Map([...body.children].map(r=>[+r.dataset.n,r]));known=source.length;
      body.replaceChildren(...(source.length?source.map(e=>have.get(e.n)||line(e)):[make("tr")]));if(!source.length){const c=make("td","nl-hint","Aucun échange pour l'instant. Pose une question à Atlas pour en voir passer.");c.colSpan=9;body.firstChild.append(c)}
    }
    function line(e){
      const r=make("tr");r.dataset.n=e.n;r.tabIndex=0;const type=make("span","nl-type nl-"+e.type.toLowerCase(),LABEL[e.type]||e.type);type.title=TYPES[e.type]||"";const put=(v,cls)=>{const c=make("td",cls);c.append(v);r.append(c)};
      put(clock(e.t),"nl-mono");put(name(e.source));put(name(e.target));put(type);put(e.label,"nl-what");put(STATES[e.state]||e.state,"nl-state nl-"+e.state);put(e.size==null?"–":`0x${e.size.toString(16).toUpperCase().padStart(4,"0")} (${bytes(e.size)})`,"nl-mono");put(e.ms==null?"–":e.ms>=1000?(e.ms/1000).toFixed(1).replace(".",",")+" s":Math.round(e.ms)+" ms","nl-mono");put(e.hex||"–","nl-mono nl-hex");
      r.onclick=()=>{const n=feed.find(e.source);if(n){view.select(n.id);view.pulse(e,performance.now()/1000)}};r.onkeydown=k=>{if(k.key==="Enter")r.onclick()};return r;
    }
    function draw(){
      if(!view)return;spin.setAttribute("aria-pressed",view.turn);const f=view.focus,parts=[["Atlas",null]];if(f?.region)parts.push([REGIONS[f.region].name,f]);else if(f?.id){const n=feed.index.get(f.id);if(n){parts.push([REGIONS[n.r].name,{region:n.r}]);for(const x of feed.path(n))if(x.r===n.r)parts.push([x.n,{id:x.id}])}}
      crumbs.replaceChildren(...parts.flatMap(([t,to],i)=>{const b=button(t.length>26?t.slice(0,25)+"…":t,i<parts.length-1?"Revenir ici":"Niveau affiché",()=>view.go(to));if(i===parts.length-1)b.setAttribute("aria-current","true");return i?[make("span","","›"),b]:[b]}));
    }
    function chart(id){
      const ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg"),values=feed.samples.map(s=>{const n=s.index.get(id);return n?s.a[n.i]:null});svg.setAttribute("viewBox","0 0 300 64");svg.setAttribute("class","nl-chart");svg.setAttribute("role","img");
      const points=values.map((v,i)=>v==null||v<0?null:[300-(values.length-1-i)*10,60-v*.56]).filter(Boolean);svg.setAttribute("aria-label",points.length?`Activité entre ${Math.min(...values.filter(v=>v>=0))} et ${Math.max(...values)} %`:"Pas encore de mesure");
      if(points.length>1){const d=points.map(p=>p.join(" ")).join("L");for(const [cls,path] of [["area",`M${points[0][0]} 62L${d}L300 62Z`],["line","M"+d]]){const p=document.createElementNS(ns,"path");p.setAttribute("d",path);p.setAttribute("class",cls);svg.append(p)}}return svg;
    }
    function examChart(history){
      const ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg"),n=history.length;
      svg.setAttribute("viewBox","0 0 300 64");svg.setAttribute("class","nl-chart");svg.setAttribute("role","img");
      svg.setAttribute("aria-label","Scores des versions retenues : "+history.map(r=>Math.round(r.score*100)+" %").join(", "));
      const points=history.map((r,i)=>[4+i*292/Math.max(1,n-1),60-r.score*56]);
      if(n>1){const line=document.createElementNS(ns,"path");line.setAttribute("class","line");line.setAttribute("d","M"+points.map(p=>p.join(" ")).join("L"));svg.append(line)}
      for(const [i,p] of points.entries()){const circle=document.createElementNS(ns,"circle"),title=document.createElementNS(ns,"title");circle.setAttribute("cx",p[0]);circle.setAttribute("cy",p[1]);circle.setAttribute("r",2.5);circle.setAttribute("fill","currentColor");title.textContent=new Date(history[i].ts*1000).toLocaleString("fr-FR")+" : "+Math.round(history[i].score*100)+" %, "+count(history[i].params)+" paramètres";circle.append(title);svg.append(circle)}
      return svg;
    }
    // Le titre d'une fiche n'est lu que si la personne le demande.
    const titles=new Map();
    function titled(id){if(titles.has(id))return row("Titre",titles.get(id));return button("Voir le titre","Lit le titre de cette fiche. Il n'est affiché qu'ici, sur ton écran",async()=>{try{titles.set(id,(await feed.get("/api/neural/titre?"+new URLSearchParams({id}))).titre||"Fiche introuvable")}catch(e){titles.set(id,e.message)}panel()},"nl-link")}
    /** Ce qui a vraiment servi à la dernière réponse, dans l'ordre. */
    function route(){
      const t=feed.trail;if(!t?.steps.length)return[];const box=make("div","nl-trail");box.append(make("h3","","Chemin de la réponse"),make("p","nl-hint","Ce qu'Atlas a donné à l'IA pour ta dernière question, dans l'ordre."));const list=make("ol");
      for(const id of t.steps){const n=feed.index.get(id),x=make("li");x.append(n?button(n.n,"Choisir cet élément",()=>{view.select(id);view.go({id})},"nl-link"):make("span","",name(id)));if(id.startsWith("note:"))x.append(" ",titles.has(id)?make("small","",titles.get(id)):titled(id));list.append(x)}
      box.append(list);return[box]}
    function panel(){
      const n=feed.index.get(feed.selected),d=feed.detail?.id===feed.selected?feed.detail:null;
      if(!n){const t=feed.totals;side.replaceChildren(...route(),make("h3","","Aucun élément choisi"),make("p","nl-hint","Clique un point pour lire ses mesures. Double-clique pour entrer dedans, Échap pour remonter. Molette : zoom. Clic droit ou Maj : déplacer."),make("p","nl-hint","Boules autour du processeur, de la carte graphique et des disques : leur travail mesuré. Plus il est fort, plus elles sont nombreuses et rapides."),...(t?[row("Éléments réels",t.nodes),row("Sans mesure d'activité",t.unknown)]:[]),make("p","nl-hint","Point brillant dans la mémoire : fiche indexée. Point pâle : pas encore."),make("p","nl-hint","Un anneau vide : l'élément existe, mais rien ne permet de mesurer son activité. Atlas l'écrit au lieu de l'inventer."),...(feed.notes||[]).map(x=>make("p","nl-hint",x+".")));return}
      const s=feed.s[n.i],a=feed.a[n.i],box=make("div","nl-node"),h=make("h3","",n.n),pill=make("span","nl-pill nl-"+s,LIFE[s]);h.append(pill);box.append(make("small","","Élément choisi"),h);
      const facts=[["Type",n.k],["Région",REGIONS[n.r].name],["Identifiant",n.id.length>44?n.id.slice(0,43)+"…":n.id],...(d?.facts||[])];box.append(...facts.map(([k,v])=>row(k,v)));
      if(d?.history?.length){const h=d.history,first=h[0],last=h[h.length-1];box.append(make("h4","","Évolution de l'examen scellé"),examChart(h),row("Versions retenues affichées",h.length),row("Première → dernière note",Math.round(first.score*100)+" % → "+Math.round(last.score*100)+" %"),make("p","nl-hint","Scores enregistrés, pas une mesure d'activité en direct."))}
      if(n.id.startsWith("note:"))box.append(titled(n.id));
      box.append(make("h4","","Activité, 30 dernières secondes"));
      if(a<0)box.append(make("p","nl-hint","Non mesurable : ni Windows ni le moteur ne donnent cette valeur."));else box.append(chart(n.id),make("p","nl-now",a+" %"));
      const bars=(d?.bars||[]);if(bars.length){box.append(make("h4","","Ressources"));for(const [k,v] of bars){const r=make("div","nl-meter"),i=make("i"),b=make("b");b.style.width=(v||0)+"%";i.append(b);r.append(make("span","",k),i,make("strong","",v==null?"–":String(v).replace(".",",")+" %"));box.append(r)}}
      const near=new Map();for(const [i,j,k] of feed.links){if(i!==n.i&&j!==n.i)continue;const other=feed.nodes[i===n.i?j:i],what=k===0?i===n.i?"Contient":"Fait partie de":k===1?i===n.i?"A lancé":"Lancé par":k===8?i===n.i?"Héberge ou est hébergé par":"Hébergé par":k===5?i===n.i?"Suivi de":"Précédé de":k===9?i===n.i?"A appris de":"A aidé":k===2?i===n.i?"Calcule sur":"Utilisé par":LINKS[k];(near.get(what)||near.set(what,[]).get(what)).push(other)}
      if(near.size){box.append(make("h4","","Relations"));for(const [k,v] of near){const p=make("p","nl-rel");p.append(make("span","",k+" : "));v.slice(0,5).forEach((x,i)=>{if(i)p.append(", ");p.append(button(x.n,"Choisir cet élément",()=>view.select(x.id),"nl-link"))});if(v.length>5)p.append(` et ${v.length-5} autres`);box.append(p)}}
      const busy=[...view.flows.values()].map(({at})=>[feed.links[at],feed.l[at]]).filter(([[i,j]])=>i===n.i||j===n.i);
      if(busy.length){const known=busy.some(x=>x[1]>=0),moving=busy.filter(x=>x[1]>0).sort((a,b)=>b[1]-a[1]);box.append(make("h4","","Transferts en cours"));for(const [[i,j],v] of moving.slice(0,8))box.append(row(feed.nodes[i===n.i?j:i].n,v+" %"));if(moving.length>8)box.append(make("p","nl-hint",`et ${moving.length-8} autres`));box.append(make("p","nl-hint",moving.length?"Part de travail mesurée sur chaque liaison. Elle règle le nombre et la vitesse des boules.":known?"Aucun travail mesuré en ce moment.":"Non mesurable sur ce PC."))}
      const e=feed.events.findLast?.(e=>feed.find(e.source)===n||feed.find(e.target)===n);if(e)box.append(make("h4","","Dernier échange"),row(clock(e.t),e.label));
      box.append(button("Entrer dans cet élément","Zoome et montre ce qu'il contient",()=>view.go({id:n.id}),"nl-main"));const at=side.scrollTop,focus=side.contains(document.activeElement)?document.activeElement.textContent:null;side.replaceChildren(box);side.scrollTop=at;if(focus)[...side.querySelectorAll("button")].find(b=>b.textContent===focus)?.focus();
    }
    function row(k,v){const r=make("div","nl-row");r.append(make("span","",k),make("b","",String(v)));return r}
    function changed(fresh){
      if(!view)return;const t=feed.totals;live.textContent=feed.error||(playing?"● Flux en direct":"❚❚ Affichage en pause");live.classList.toggle("nl-bad",!!feed.error);
      if(t){const f=n=>n.toLocaleString("fr-FR");counts.textContent=`Nœuds : ${f(t.nodes)} (actifs : ${f(t.a)} · en veille : ${f(t.v)} · hors ligne : ${f(t.h)})`+(view.cells?.total?` · Neurones d'Atlas : ${f(view.cells.own)}${view.cells.away?` ici, ${f(view.cells.away)} sur tes autres PC`:""}, ${view.cells.each===1&&(view.cells.real||!view.cells.away)?"tous dessinés":view.cells.each===1?"ceux d'ici tous dessinés":"1 point pour "+f(view.cells.each)}`:"")+(view.cells?.tried?` · Essais : ${f(view.cells.tried)} neurones, ${view.cells.triesEach===1?"tous dessinés":"1 point pour "+f(view.cells.triesEach)}`:"")+(t.memory?` · Mémoire : ${f(t.memory)} éléments, ${!view.cells?.real?"en partie dessinés":view.cells.storeEach===1?"tous dessinés":"1 point pour "+f(view.cells.storeEach)}`:"")+(view.share<1?" · Dessin allégé : la carte graphique peine":"");counts.title=`${t.unknown} éléments existent sans que leur activité soit mesurable`;cost.textContent=`Coût : ${String(feed.cost).replace(".",",")} ms par mesure · ${view.accelerated?"WebGL":"sans carte graphique"} · ${view.fps||0} images/s`;cost.title="Temps de calcul pris par cette vue. Elle ralentit d'elle-même quand la carte graphique travaille pour l'IA, et s'arrête quand on ne la voit pas."}
      note.textContent=feed.nodes.length?"":feed.error||"Atlas prend ses premières mesures…";
      if(fresh){draw();const seen=new Set();list.replaceChildren(...feed.nodes.filter(n=>n.z<2&&!seen.has(n.n)&&seen.add(n.n)).slice(0,400).map(n=>new Option(n.k,n.n)))}
      news();resourceNews();if(playing)panel();
    }
    changed(true);rows();
    return{view,root,destroy(){view.destroy();root.replaceChildren();root.classList.remove("nl")}};
  }
  /** Pour le signe de vie de la fenêtre : ce qui était dessiné, si elle se fige. */
  const health=()=>{const v=feed.seen().find(v=>!v.mini);return{drawn:!!v,quality:v?.density||chosenQuality(),points:v?(v.cells?.data.length||0)/4+(v.count||0):0,gpu:Math.round(v?.gpu||0)}};
  return{mount,view:(box,options)=>new View(box,options),feed,health};
})();
