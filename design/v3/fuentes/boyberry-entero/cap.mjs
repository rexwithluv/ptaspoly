// node cap.mjs <base local con zz-bb> <sesión guardada.json> <carpeta>: una captura por lámina de pagina.svelte
import { createRequire } from 'node:module';
const { chromium } = createRequire(new URL('../../../../e2e/', import.meta.url).pathname)('playwright'), [B, STATE, OUT] = process.argv.slice(2), b = await chromium.launch();
const c = await b.newContext({ storageState: STATE, viewport: { width: 1200, height: 900 }, deviceScaleFactor: 1.5, locale: 'es-ES', reducedMotion: 'reduce' }), p = await c.newPage();
p.on('pageerror', (e) => console.log('ERR', e.message));
for (const v of ['casillas', 'guino', 'bote', 'puertas', 'voz', 'fichas']) {
  await p.goto(`${B}/zz-bb?v=${v}`); await p.locator('main[data-ready]').waitFor({ timeout: 20000 }); await p.addStyleTag({ content: '.toast,.toasts,.push-notice,.seasonal{display:none!important}' });
  await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(900); await p.locator('main[data-ready]').screenshot({ path: `${OUT}/${v}.png` });
}
await b.close();
