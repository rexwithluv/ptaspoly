// node capturar.cjs - <id> <estado.json> <carpeta>: el final y las estadísticas de una partida acabada
const { chromium } = require('playwright'); const [,,S,id,state,out]=process.argv; const B='http://localhost:5198';
(async()=>{const b=await chromium.launch(); const errs=[];
 await Promise.all([['movil',390,844,'light'],['pc',1280,1000,'light'],['movil-osc',390,844,'dark']].map(async([n,w,h,cs])=>{const c=await b.newContext({viewport:{width:w,height:h},deviceScaleFactor:2,locale:'es-ES',colorScheme:cs,storageState:state,reducedMotion:'reduce'}); const p=await c.newPage(); p.on('pageerror',e=>errs.push(n+' '+e.message)); p.on('console',m=>m.type()==='error'&&errs.push(n+' '+m.text().slice(0,200)));
  await p.goto(`${B}/games/${id}`); await p.locator('.end').waitFor(); for(let k=0;k<3;k++) for(const t of ['Vale','Entendido','Ver el final']){const x=p.getByRole('button',{name:t,exact:true}); if(await x.isVisible().catch(()=>false)) await x.click().catch(()=>{});}
  await p.waitForTimeout(600); await p.screenshot({path:`${out}/final-${n}.png`});
  await p.goto(`${B}/games/${id}/stats`); await p.locator('.chart').waitFor().catch(()=>{}); await p.waitForTimeout(400); await p.screenshot({path:`${out}/stats-${n}.png`,fullPage:true});
 })); console.log(errs.join('\n')||'no errors'); await b.close();})();
