// node cap.mjs <base local con zz-tr> <sesión guardada.json> <salida.jpg>
import { createRequire } from 'node:module';
const { chromium } = createRequire(new URL('../../../../e2e/', import.meta.url).pathname)('playwright'), [B, STATE, OUT] = process.argv.slice(2), b = await chromium.launch();
const p = await (await b.newContext({ storageState: STATE, viewport: { width: 1300, height: 900 }, deviceScaleFactor: 1.5, locale: 'es-ES', reducedMotion: 'reduce' })).newPage();
p.on('pageerror', (e) => console.log('ERR', e.message)); await p.goto(`${B}/zz-tr`); await p.locator('main[data-ready]').waitFor({ timeout: 20000 });
await p.addStyleTag({ content: '.toast,.toasts,.push-notice,.seasonal{display:none!important}' }); await p.evaluate(() => { scrollTo(0, 0); return document.fonts.ready; }); await p.waitForTimeout(1200);
await p.locator('main[data-ready]').screenshot({ path: OUT, type: 'jpeg', quality: 88 }); await b.close();
