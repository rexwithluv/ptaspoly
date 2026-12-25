// node crear-partida.mjs <bots> <rondas> <estado.json>: crea una partida con bots en el stack local de pruebas y escribe su id
// plays a whole game with bots, and prints its id and account
import { createRequire } from 'node:module'; const { chromium } = createRequire('/home/user/v3/e2e/')('playwright');
const B='http://localhost:5198', b=await chromium.launch(), c=await b.newContext({locale:'es-ES'}), p=await c.newPage(); await p.goto(B+'/hello');
const call=(m,u,d)=>p.evaluate(async([m,u,d])=>{const r=await fetch('/api'+u,{method:m,headers:{'X-Requested-With':'ptaspoly','Content-Type':'application/json'},body:d?JSON.stringify(d):undefined});const j=await r.json().catch(()=>null);if(!r.ok)throw new Error(u+r.status+JSON.stringify(j));return j},[m,u,d]);
const n=+(process.argv[2]??4), rounds=+(process.argv[3]??30), email=`st${Date.now()}@example.com`;
await call('POST','/auth/register',{email,password:'una frase bastante larga',display_name:'Uxía',piece:'crab',address:'f',accept_legal:true,adult:true});
const g=await call('POST','/games',{name:'Partida de los domingos',settings:{max_players:6,rules:{max_rounds:rounds,free_parking_pot:true}}}).catch(()=>call('POST','/games',{name:'Partida de los domingos',settings:{max_players:6,rules:{max_rounds:rounds}}}));
for(let i=0;i<n;i++) await call('POST',`/games/${g.id}/bots`);
await call('POST',`/games/${g.id}/start`); await call('POST',`/games/${g.id}/autopilot`,{on:true}).catch(e=>console.error(e.message));
await c.storageState({path:process.argv[4]}); console.log(g.id); await b.close();
