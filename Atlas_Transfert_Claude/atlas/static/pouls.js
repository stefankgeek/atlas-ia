"use strict";
// Signe de vie de la fenêtre (v0.86.0) : si elle se fige, Atlas le remarque et le note. Une fenêtre cachée ou fermée le dit, son silence est normal.
(()=>{
  const id=crypto.randomUUID(),token=document.querySelector('meta[name="atlas-token"]')?.content||"",live=document.body.classList.contains("nl-page");
  const send=seen=>fetch("/api/pouls",{method:"POST",keepalive:true,headers:{"Content-Type":"application/json","X-Local-Token":token},body:JSON.stringify({id,seen,window:live?"live":"atlas",...window.NeuralLive?.health()})}).catch(()=>{});
  const beat=()=>send(!document.hidden);
  beat();setInterval(()=>{if(!document.hidden)beat()},3000);
  document.addEventListener("visibilitychange",beat);addEventListener("pagehide",()=>send(false));addEventListener("pageshow",beat);
  // Une question de Windows arrête la page tant que la personne n'a pas répondu : ce n'est pas un blocage.
  for(const name of ["alert","confirm","prompt"]){const ask=window[name].bind(window);window[name]=(...x)=>{send(false);try{return ask(...x)}finally{beat()}}}
})();
