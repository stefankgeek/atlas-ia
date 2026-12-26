/* v0.52.0 : une puce ATmega328P (Arduino Uno et Nano) imitée instruction par instruction par avr8js, à l'écart de la page.
   v0.52.0 : la puce RP2040 du Raspberry Pi Pico aussi, par rp2040js.
   v0.52.0 : et l'ESP32, par esp32-emu : ses deux cœurs et le vrai système d'Espressif, sans Wi-Fi ni Bluetooth.
   Reçoit le programme traduit et les tensions que le circuit met sur les entrées ; rend ce que le programme fait de ses broches et ce qu'il écrit. */
const HZ=16e6,SLICE=8000,FAST=200,BIN=.02;
onmessage=async e=>{try{postMessage({id:e.data.id,...await (e.data.flash32?esp:e.data.bin?pico:run)(e.data)})}catch(x){postMessage({id:e.data.id,erreur:String(x&&x.message||x).slice(0,300)})}};

function load(hex){
  const program=new Uint16Array(0x4000),bytes=new Uint8Array(program.buffer);
  for(const line of hex.split("\n")){
    if(line[0]!==":"||line.slice(7,9)!=="00")continue;
    const n=parseInt(line.slice(1,3),16),at=parseInt(line.slice(3,7),16);
    for(let i=0;i<n&&at+i<bytes.length;i++)bytes[at+i]=parseInt(line.slice(9+2*i,11+2*i),16);
  }
  return program;
}

/** Une sortie hachée très vite (analogWrite, tone) devient un niveau moyen et une fréquence ; le reste garde chaque changement. */
function shorten(edges,end){
  const out=[],add=(t,v,hz)=>{const last=out[out.length-1];if(last&&Math.abs(last[1]-v)<.012&&(hz>0)===(last[2]>0))return;if(last&&t<=last[0])t=last[0]+1e-6;out.push([+t.toFixed(6),+v.toFixed(3),Math.round(hz)])};
  let k=0,level=0;
  for(let from=0;from<end;from+=BIN){
    const to=Math.min(end,from+BIN),first=k;while(k<edges.length&&edges[k][0]<to)k++;
    const inside=edges.slice(first,k);
    if(inside.length/(2*BIN)<FAST){for(const [t,v] of inside){level=v;add(t,v,0)}if(out.length&&out[out.length-1][2])add(from,level,0);continue}
    let high=0,at=from,now=level;for(const [t,v] of inside){if(now)high+=t-at;at=t;now=v}if(now)high+=to-at;level=now;
    add(from,high/(to-from),inside.length/(2*BIN));
  }
  return out;
}

/** Tension d'une entrée à cet instant, entre deux points de la courbe du circuit. */
const at=(row,p,t)=>{while(p.k<row.length-2&&row[p.k+1][0]<=t)p.k++;const a=row[p.k],b=row[Math.min(p.k+1,row.length-1)],d=b[0]-a[0];return d>0?a[1]+(b[1]-a[1])*Math.min(1,Math.max(0,(t-a[0])/d)):a[1]};

function run({hex,duree,entrees,volts}){
  if(!self.avr8js)importScripts("/vendor/avr8js/avr8js.min.js");
  const A=avr8js,cpu=new A.CPU(load(hex)),ports=[A.portDConfig,A.portBConfig,A.portCConfig].map(c=>new A.AVRIOPort(cpu,c)),place=n=>n<8?[0,n]:n<14?[1,n-8]:[2,n-14];
  for(const t of [A.timer0Config,A.timer1Config,A.timer2Config])new A.AVRTimer(cpu,t);
  const serial=new A.AVRUSART(cpu,A.usart0Config,HZ),adc=new A.AVRADC(cpu,A.adcConfig);new A.AVRSPI(cpu,A.spiConfig,HZ);new A.AVRTWI(cpu,A.twiConfig,HZ);new A.AVREEPROM(cpu,new A.EEPROMMemoryBackend(1024));
  let text="";serial.onByteTransmit=b=>{if(text.length<20000)text+=String.fromCharCode(b)};adc.avcc=volts;adc.aref=volts;
  const pins=[];for(let n=0;n<20;n++){const [p,b]=place(n);pins.push({port:ports[p],bit:b,was:2,out:false,edges:[],row:entrees[n]||null,k:0,read:false})}
  const look=()=>{const t=cpu.cycles/HZ;for(const p of pins){
    const s=p.port.pinState(p.bit);if(s===p.was)continue;
    if(s<2){const v=s;if(!p.out||p.level!==v){if(p.edges.length<400000)p.edges.push([t,v]);p.level=v}p.out=true}else if(p.out&&p.level){p.edges.push([t,0]);p.level=0}
    p.was=s}};
  ports.forEach(p=>p.addListener(look));
  const feed=t=>pins.forEach((p,n)=>{
    if(p.row&&p.row.length){const v=at(p.row,p,t);if(n>=14)adc.channelValues[n-14]=Math.max(0,v);p.read=p.read?v>.3*volts:v>.6*volts;p.port.setPin(p.bit,p.read)}
    else if(p.was===3)p.port.setPin(p.bit,true)});
  for(const n of [6,7])adc.channelValues[n]=0;
  const extra=[20,21].map(n=>({row:entrees[n]||null,k:0}));
  const total=duree*HZ;                                              // les 30 premières ms : l'alimentation monte, et une vraie carte attend avant de lire
  while(cpu.cycles<total){
    const t=cpu.cycles/HZ,stop=Math.min(total,cpu.cycles+SLICE);feed(Math.max(t,.03));extra.forEach((p,i)=>{if(p.row&&p.row.length)adc.channelValues[6+i]=Math.max(0,at(p.row,p,t))});
    while(cpu.cycles<stop){A.avrInstruction(cpu);cpu.tick()}
  }
  const sorties={},rappels=[];pins.forEach((p,n)=>{if(p.out)sorties[n]=shorten(p.edges,duree);else if(p.was===3)rappels.push(n)});
  return {sorties,rappels,serie:text};
}

const octets=t=>Uint8Array.from(atob(t),c=>c.charCodeAt(0));
function pico({bin,demarrage,duree,entrees,volts}){
  if(!self.rp2040js)importScripts("/vendor/rp2040js/rp2040js.min.js");
  const R=rp2040js,sim=new R.Simulator(),chip=sim.rp2040,clock=sim.clock,core=chip.core,quiet=()=>{};
  chip.logger={debug:quiet,info:quiet,warn:quiet,error:quiet};chip.loadBootrom(new Uint32Array(octets(demarrage).buffer));chip.flash.set(octets(bin),0);
  let text="",wire="";const usb=new R.USBCDC(chip.usbCtrl),read=new TextDecoder();
  usb.onSerialData=b=>{if(text.length<20000)text+=read.decode(b,{stream:true})};chip.uart[0].onByte=b=>{if(wire.length<20000)wire+=String.fromCharCode(b)};
  // Le Pico met un dixième de seconde à démarrer : l'essai commence quand le programme prend la main, comme sur une carte déjà allumée.
  const pins=[];let from=0;
  const now=()=>clock.nanos/1e9;
  chip.gpio.forEach((g,n)=>{if(n>28)return;const p={g,out:false,level:0,was:2,edges:[],row:entrees[n]||null,k:0,read:false};pins.push(p);
    g.addListener(v=>{if(v===p.was)return;
      if(v<2){if(!p.out||p.level!==v){if(p.edges.length<400000)p.edges.push([now(),v]);p.level=v}p.out=true;g.setInputValue(!!v)}
      else{if(p.out&&p.level){p.edges.push([now(),0]);p.level=0}if(v===3&&!p.row)g.setInputValue(true)}
      p.was=v})});
  const feed=t=>pins.forEach((p,n)=>{if(!p.row||!p.row.length||p.was<2)return;const v=at(p.row,p,t);if(n>=26)chip.adc.channelValues[n-26]=Math.min(4095,Math.max(0,Math.round(v/volts*4095)));
    p.read=p.read?v>.3*volts:v>.6*volts;p.g.setInputValue(p.read)});
  core.PC=0x10000000;const cycle=1e9/125e6,end=(duree+.1)*1e9;let next=0;
  while(clock.nanos<end){
    if(clock.nanos>=next){feed(Math.max(clock.nanos/1e9-.1,.03));next=clock.nanos+1e6}
    if(core.waiting){const n=clock.nanosToNextAlarm;clock.tick(n>0?Math.min(n,1e6):cycle)}else clock.tick(core.executeInstruction()*cycle);
  }
  const sorties={},rappels=[];pins.forEach((p,n)=>{if(p.out){const row=shorten(p.edges.map(([t,v])=>[Math.max(0,t-.1),v]),duree);if(row.length)sorties[n]=row}else if(p.was===3)rappels.push(n)});
  return {sorties,rappels,serie:text||wire};
}

/** Le moteur et la mémoire de démarrage arrivent avec la demande : ce programme-ci n'a aucun accès au réseau. */
async function esp({flash32,vu,moteur,demarrage32,duree,entrees,volts}){
  self.SharedArrayBuffer??=new WebAssembly.Memory({shared:true,initial:0,maximum:0}).buffer.constructor;      // la mémoire de l'imitation ; rien n'est partagé avec une autre page
  if(!self.esp32emu)importScripts("/vendor/esp32emu/esp32emu.min.js");
  const said={...console},quiet=()=>{};console.log=console.warn=console.error=quiet;
  try{
    const chip=new esp32emu.ESP32({flashSizeMB:4,strapValue:0x13,mmuPages:64,analogInputs:{}});
    for(const [at,data] of flash32)chip.flash.set(octets(data),at);
    chip.loadROM(new Uint8Array(demarrage32));await chip.loadWasm(new Uint8Array(moteur),"wasm");
    chip.gpio.strapValue=0x13;chip.reset();for(let p=0;p<64;p++)chip.mmuTablePro[p]=chip.mmuTableApp[p]=p;
    const [c0,c1]=chip._wasmCores,X=chip._wasmLoader.exports,cpu=chip.cores[0],HERTZ=160e6;
    chip.cores[1].enabled=true;c1.enabled=true;chip.gpio.strapValue=0x13;chip._wasmLoader.seedNativeGpio();
    let text="",start=-1;chip.uart[0].onTX=b=>{if(start>=0&&text.length<20000)text+=String.fromCharCode(b)};
    const pins=[];for(let n=0;n<40;n++)pins.push({out:false,level:0,mode:0,edges:[],row:entrees[n]||null,k:0,read:null,pwm:0});
    const now=()=>(chip.cycles-start)/HERTZ,idle=()=>c0._idleView[0]&&!c0._pendingIntView[0]&&c1._idleView[0]&&!c1._pendingIntView[0];
    const put=(p,t,v)=>{if(p.level!==v||!p.out){if(p.edges.length<400000)p.edges.push([t,v]);p.level=v}p.out=true};
    chip.onGpioOutChange(list=>{if(start>=0)for(const c of list){const p=pins[c.pin];if(p){p.last=c.level;if((p.mode&3)===3&&!p.pwm)put(p,now(),c.level?1:0)}}});
    const lit=(n,on)=>{const p=pins[n];if(p.read!==on){p.read=on;X.native_gpio_set_pin_input(n,on?1:0)}};
    const hacher=(p,t,v,hz)=>{if(p.pwm!==hz||p.duty!==v){p.pwm=hz;p.duty=v;p.out=true;p.edges.push([t,v,v>0&&v<1?hz:0])}};
    const feed=t=>{
      for(let i=0;i<40;i+=4){const w=cpu.readUint32(vu+4+i)>>>0;for(let b=0;b<4;b++){const p=pins[i+b],m=w>>>8*b&255;if(p&&m!==p.mode){p.mode=m;if((m&3)===3)put(p,t,p.last?1:0)}}}
      const used=new Set();for(let c=0;c<16;c++){const n=chip.getLedcPin(c),p=pins[n];if(!p)continue;used.add(p);
        const m=(c>>3)*4+chip.getLedcTimer(c)%4,full=2**(cpu.readUint32(vu+108+(m&4))>>>8*(m&3)&255),hz=chip.getLedcFreq(c)||1;
        hacher(p,t,Math.min(1,(cpu.readUint32(vu+44+4*c)>>>0)/full),hz)}
      const dac=cpu.readUint32(vu+116);[25,26].forEach((n,i)=>{const v=dac>>>16*i&65535;if(v&256){used.add(pins[n]);hacher(pins[n],t,(v&255)/255,1e5)}});      // dacWrite : une vraie tension, sans hachage
      for(const p of pins)if(p.pwm&&!used.has(p)){p.pwm=0;p.edges.push([t,0,0]);p.level=0}
      const u=Math.max(t,.03);
      pins.forEach((p,n)=>{if(p.row&&p.row.length){const v=at(p.row,p,u);chip.setAnalogInput(n,Math.min(volts,Math.max(0,v)));lit(n,p.read?v>.3*volts:v>.6*volts)}else if((p.mode&3)===1)lit(n,!!(p.mode&4))});
    };
    let next=0,limit=0;const ready=Date.now()+60000;
    for(;;){                                                                   // l'imitation croit le cœur à 40 MHz : sans le vrai 240 MHz, millis() et delay() ne compteraient pas le même temps
      chip.step();if(start>=0)chip.cycles+=1024;chip.clocks.root.fireDueEvents();              // trois fois plus de temps par paquet d'instructions : le rythme d'une vraie puce
      if(idle())chip.cycles+=X.native_idle_advance(chip.cycles>>>0);else{X.native_set_clock_state(chip.cycles>>>0);X.native_pump_events()}
      if(start<0){if(limit++%64===0){if(cpu.readUint32(vu)===1){start=chip.cycles;chip.clocks.cpu.multiplier=240e6/chip.clocks.sysclk.frequency}else if(Date.now()>ready)throw Error("Le programme de l'ESP32 n'a pas démarré.")}else continue;if(start<0)continue}
      const t=now();if(t>=next){feed(t);next=t+.001}
      if(t>=duree)break;
    }
    const sorties={},rappels=[];pins.forEach((p,n)=>{if(p.out)sorties[n]=mixed(p.edges,duree);else if((p.mode&7)===5)rappels.push(n)});
    return {sorties,rappels,serie:text};
  }finally{Object.assign(console,said)}
}

/** Sur l'ESP32, analogWrite passe par un circuit à part, dont on connaît déjà le niveau moyen et la fréquence. */
function mixed(edges,end){
  if(!edges.some(e=>e[2]))return shorten(edges.map(e=>[e[0],e[1]]),end);
  const out=[];for(const [t,v,hz=0] of edges){const last=out[out.length-1];if(last&&t<=last[0]+1e-6)out.pop();out.push([+t.toFixed(6),+v.toFixed(3),Math.round(hz)])}return out;
}
