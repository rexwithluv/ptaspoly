import { chromium, B, readFileSync } from './base.mjs';
const O = '../bb-shots/', S = JSON.parse(readFileSync(O + 'set.json')), b = await chromium.launch();
for (const [d, w, h] of [['pc', 1440, 950], ['mob', 390, 844]]) { const ctx = await b.newContext({ storageState: S.st[0], viewport: { width: w, height: h }, locale: 'es-ES', deviceScaleFactor: 2 }), p = await ctx.newPage(); p.on('pageerror', (e) => console.log(e.message));
  await p.goto(B + '/boards/boyberry'); await p.waitForSelector('.board', { timeout: 20000 }); await p.waitForTimeout(1200); await p.locator('.board').first().screenshot({ path: `${O}serv-${d}.png` });
  if (d === 'pc') console.log(await p.locator('.board').first().evaluate((e) => [...e.querySelectorAll('button,a,[class*=sq]')].map((x) => (x.getAttribute('aria-label') ?? x.innerText).slice(0, 60)).filter((t) => /cond|toall|hielo|clima/i.test(t)))); }
await b.close();
