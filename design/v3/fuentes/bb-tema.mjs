import { chromium, B, readFileSync, api } from './base.mjs';
const O = '../bb-shots/t-', S = JSON.parse(readFileSync('../bb-shots/set.json')), [, , sc = '1', ...only] = process.argv;
const b = await chromium.launch(), G = `/games/${S.gid}`, L = `/games/${S.lobby}`;
const tab = (n) => async (p) => { await p.getByRole('tab', { name: n }).click(); await p.waitForTimeout(500); };
const J = [['juego', G, null, 1], ['sala', L, null, 1], ['props', G, tab('Propiedades')], ['tratos', G, async (p) => { await tab('Tratos')(p); await p.getByRole('button', { name: /Proponer intercambio/ }).click().catch(() => {}); await p.waitForTimeout(400); }], ['chat', G, tab('Chat')], ['historial', G, tab('Historial')],
  ['ficha', L, async (p) => { await p.getByRole('button', { name: /^Cambiar ficha/ }).click(); await p.waitForTimeout(700); }, 1], ['casilla', G, async (p) => { await p.locator('.sq').nth(16).click(); await p.waitForTimeout(700); }, 1], ['menu', G, async (p) => { await p.getByRole('button', { name: /menú de tu cuenta/ }).click(); await p.waitForTimeout(500); }]];
for (const [d, w, h] of [['pc', 1440, 950], ['mob', 390, 844]]) {
  const ctx = await b.newContext({ storageState: S.st[0], viewport: { width: w, height: h }, deviceScaleFactor: +sc, locale: 'es-ES' }), p = await ctx.newPage(); p.on('pageerror', (e) => console.log(e.message));
  for (const [k, u, f, both] of J) { if (only.length ? !only.includes(k) : (d === 'pc') !== !!both && !both) continue; await p.goto(B + u); await p.waitForSelector(u === G ? '.board' : '.seats, .table, h2'); await p.waitForTimeout(1400); await f?.(p).catch((e) => console.log(k, d, e.message.split('\n')[0])); await p.screenshot({ path: `${O}${k}-${d}.png` }); }
  if (d === 'pc' && !only.length) { await p.goto(B + '/'); await p.waitForTimeout(1200); console.log('al salir', await p.evaluate(() => document.documentElement.dataset.skin + ' ' + document.documentElement.dataset.mode)); }
}
await b.close();
