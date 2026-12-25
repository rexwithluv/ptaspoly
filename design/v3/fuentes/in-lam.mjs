import { chromium } from './base.mjs'; import { readFileSync } from 'node:fs';
const O = '../pf-shots/', S = './salida/inicio/';
const im = (n, w) => `<img style="width:${w}px" src="data:image/png;base64,${readFileSync(O + n + '.png').toString('base64')}">`;
const fig = ([t, n], w) => `<div>${t}${im(n, w)}</div>`, b = await chromium.launch();
const pages = { '1-inicio': [390 + 900 + 28 + 56, `<div class=r>${fig(['En el móvil', 'in-m'], 390)}${fig(['En el ordenador', 'in-pc'], 900)}</div>`],
  '2-plaza': [3 * 418 + 28, `<div class=g>${[['De día', 'pz-dia'], ['Un día de orballo', 'pz-orballo'], ['De noche', 'pz-noche'], ['Con tres personas', 'pz-tres'], ['Sin nadie todavía', 'pz-nadie']].map((x) => fig(x, 390)).join('')}</div>`] };
for (const [out, [w, html]] of Object.entries(pages)) { const p = await b.newPage({ deviceScaleFactor: 2, viewport: { width: w, height: 400 } });
  await p.setContent(`<style>body{margin:0;background:#f6eedb;color:#1f1a14;font:700 20px Georgia,serif;padding:28px}.r{display:flex;gap:28px;align-items:flex-start}.g{display:grid;grid-template-columns:repeat(3,390px);gap:28px}img{display:block;margin-top:10px;border:2px solid #1f1a14;border-radius:6px;box-sizing:border-box}</style>${html}`);
  await p.waitForTimeout(400); await p.screenshot({ path: S + out + '.png', fullPage: true }); }
await b.close();
