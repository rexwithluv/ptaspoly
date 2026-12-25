import { createRequire } from 'node:module'; const { chromium } = createRequire('../../../../e2e/')('playwright');
const S = './salida/cj/', b = await chromium.launch();
const L = [['c1', 390], ['c2', 390], ['c3', 390], ['r1', 390], ['j1', 390], ['j2', 390], ['j3', 390], ['jg', 390], ['c2', 700, 'c2pc'], ['j1', 700, 'j1pc']];
const one = async ([v, w, n = v]) => { const c = await b.newContext({ viewport: { width: w, height: 700 }, deviceScaleFactor: 2, locale: 'es-ES', reducedMotion: 'reduce', colorScheme: 'light' }), p = await c.newPage(); p.on('pageerror', (e) => console.log(n, e.message));
  await p.route('**/api/**', (r) => r.fulfill({ status: 401, json: { error: 'x' } })); await p.goto('http://localhost:5199/login/lamina?v=' + v); await p.locator('.m .card').first().waitFor({ timeout: 40000 }); await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(400);
  const o = await p.evaluate(() => [document.documentElement.scrollWidth - innerWidth, document.documentElement.dataset.skin]); await p.locator('.m').screenshot({ path: S + n + '.png' }); console.log(n, o.join(' ')); await c.close(); };
await one(L[0]); await Promise.all(L.slice(1).map(one)); await b.close();
