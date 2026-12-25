import { chromium, B, readFileSync } from './base.mjs';
const O = '../bb-shots/', S = JSON.parse(readFileSync(O + 'set.json')), [, , theme = 'tradicional', mode = 'light', ...only] = process.argv;
const b = await chromium.launch(), T = { game: `/games/${S.gid}`, lobby: `/games/${S.lobby}`, board: '/boards/boyberry', def: '/boards/default' };
await Promise.all([['pc', 1440, 950], ['mob', 390, 844]].flatMap(([d, w, h]) => Object.entries(T).filter(([k]) => !only.length || only.includes(k) || only.includes(d + k)).map(async ([k, u]) => {
  const ctx = await b.newContext({ storageState: S.st[0], viewport: { width: w, height: h }, locale: 'es-ES', colorScheme: mode });
  await ctx.addInitScript(([t, m]) => { localStorage.setItem('ptaspoly.theme', t); localStorage.setItem('ptaspoly.mode', m); }, [theme, mode]);
  const p = await ctx.newPage(); p.on('pageerror', (e) => console.log(k, d, e.message)); await p.goto(B + u); await p.waitForSelector(k === 'lobby' ? '.table, h2' : '.board', { timeout: 20000 }); await p.waitForTimeout(1500);
  await p.evaluate(([t, m]) => { document.documentElement.dataset.skin = t; document.documentElement.dataset.mode = m; }, [theme, mode]);
  await p.screenshot({ path: `${O}${k}-${d}-${theme}-${mode}.png` });
}))); await b.close();
