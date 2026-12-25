// node cap-portada.mjs <carpeta>: la portada (dos propuestas) y la bienvenida, con la app local en http://localhost:5198
import { createRequire } from 'node:module'; import { mkdirSync } from 'node:fs'; import { resolve } from 'node:path';
const R = new URL('../../../../', import.meta.url).pathname, { chromium } = createRequire(R + 'e2e/')('playwright'), S = resolve(process.argv[2] ?? 'salida') + '/'; mkdirSync(S, { recursive: true });
const b = await chromium.launch();
await Promise.all([['a', 390], ['b', 390], ['w', 390], ['a', 1280], ['b', 1280]].map(async ([v, w]) => {
  const c = await b.newContext({ viewport: { width: w, height: 844 }, deviceScaleFactor: 2, locale: 'es-ES', reducedMotion: 'reduce', colorScheme: 'light' }), p = await c.newPage(); p.on('pageerror', (e) => console.log(v, e.message));
  await p.goto('http://localhost:5198/login/lamina?v=' + v); await p.locator('.m').waitFor({ timeout: 60000 }); await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(700);
  await p.addStyleTag({ content: 'header{position:static!important}' });
  console.log(v, w, await p.evaluate(() => [document.documentElement.scrollWidth - innerWidth, document.documentElement.scrollHeight].join(' '))); await p.screenshot({ path: `${S}${v}-${w}.png`, fullPage: true }); await c.close(); }));
await b.close();
