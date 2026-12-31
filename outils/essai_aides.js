// Vrai clic sur chaque « i » : node outils/essai_aides.js http://127.0.0.1:8765/ (Atlas ouvert, Playwright installé).
// Échoue si un texte ne s'affiche pas, si un « i » ferme son bloc, ou si une page se casse.
// NAVIGATEUR=chrome : le Chrome déjà installé, avec playwright-core.
const {chromium}=require(process.env.NAVIGATEUR?"playwright-core":"playwright");
(async()=>{
  const browser=await chromium.launch({channel:process.env.NAVIGATEUR}),page=await browser.newPage({viewport:{width:1280,height:800}}),errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  await page.goto(process.argv[2]);await page.waitForFunction(()=>typeof state!=="undefined"&&state.status);
  await page.evaluate(()=>document.getElementById("neural-open").click());await page.waitForSelector("#neural-dialog .nl-head .info");
  const [total,bad]=await page.evaluate(()=>{
    const all=[...document.querySelectorAll("button[data-info]")],bad=[];
    document.querySelectorAll("dialog[open]").forEach(d=>d.close());
    for(const b of all){
      // Rend l'écran visible, comme si la personne l'avait ouvert.
      const shown=[];for(let e=b;e&&e!==document.body;e=e.parentElement){if(e.hidden||e.classList.contains("hidden")){shown.push([e,e.hidden,e.classList.contains("hidden")]);e.hidden=false;e.classList.remove("hidden")}if(e.tagName==="DETAILS"&&!b.closest("summary"))e.open=true;if(e.tagName==="DIALOG")e.showModal()}
      const text=()=>[...document.querySelectorAll(".info-text")].some(p=>p.dataset.text===INFOS[b.dataset.info]&&p.getClientRects().length);
      b.click();if(!text())bad.push(b.dataset.info+" : rien ne s'affiche");
      b.click();if(text())bad.push(b.dataset.info+" : ne se referme pas");
      document.querySelectorAll("dialog[open]").forEach(d=>d.close());shown.forEach(([e,h,c])=>{e.hidden=h;e.classList.toggle("hidden",c)});
    }
    return [all.length,bad];
  });
  // « Partager » doit ouvrir le partage de la conversation, pas celui entre deux PC.
  await page.evaluate(()=>{document.getElementById("share").disabled=false;document.getElementById("share").click()});
  if(!await page.locator("#chat-share-dialog").isVisible())bad.push("« Partager » n'ouvre pas le bon écran");
  await browser.close();
  console.log(total+" « i » essayés, "+bad.length+" en échec");[...bad,...errors].forEach(t=>console.log("ÉCHEC "+t));
  process.exit(bad.length||errors.length?1:0);
})();
