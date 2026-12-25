// node cap.mjs <base local> <sesión guardada.json> <carpeta> [cartas.json|definitivas.json] [340x460]: cada texto de cartas.json dentro de la carta de la app.
// Necesita una ruta de paso, src/routes/zz-cartas, con <CardReveal> y sus datos en la dirección (no va en la app).
import { createRequire } from 'node:module'; import { readFileSync } from 'node:fs';
const { chromium } = createRequire(new URL('../../../../e2e/', import.meta.url).pathname)('playwright'), [B, STATE, OUT, FILE = 'cartas.json', SIZE = '340x460'] = process.argv.slice(2), [width, height] = SIZE.split('x').map(Number), b = await chromium.launch();
const c = await b.newContext({ storageState: STATE, viewport: { width, height }, deviceScaleFactor: 2, locale: 'es-ES', reducedMotion: 'reduce' }), all = JSON.parse(readFileSync(new URL(FILE, import.meta.url)));
for (const [k, list] of Object.entries(all)) for (const [i, [, deck, text]] of list.entries()) {
  const p = await c.newPage(), q = new URLSearchParams({ deck, text, name: deck === 'chance' ? 'Guiño' : 'Bote', icon: deck === 'chance' ? 'star' : 'chest' });
  await p.goto(`${B}/zz-cartas?${q}`); await p.locator('.front p').waitFor({ timeout: 8000 }); await p.evaluate(() => { const d = document.documentElement.dataset; d.skin = 'boyberry'; d.mode = 'dark'; d.board = 'boyberry'; }); await p.addStyleTag({ content: '.overlay{background:var(--bg)!important;z-index:9999!important}.toast,.toasts,.push-notice{display:none!important}' }); await p.waitForTimeout(1500);
  const over = await p.locator('.front').evaluate((e) => e.scrollHeight - e.clientHeight); if (over > 0) console.log(k, i, 'no cabe', over);
  await p.screenshot({ path: `${OUT}/${k}-${i}.png` }); await p.close();
}
await b.close();
