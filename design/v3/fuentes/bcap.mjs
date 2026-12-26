import { chromium, B, D, saved } from './base.mjs'; import { writeFileSync } from 'node:fs';
const b = await chromium.launch(), c = await b.newContext({ storageState: saved().st.ana, viewport: { width: 1280, height: 1000 }, deviceScaleFactor: 2, locale: 'es-ES', reducedMotion: 'reduce' }), p = await c.newPage();
await p.goto(B + '/boards/boyberry'); await p.locator('main h1').first().waitFor(); await p.waitForTimeout(900);
await p.screenshot({ path: D + 'm/bb-page.png', fullPage: true });
const info = await p.evaluate(() => [...document.querySelectorAll('main *')].filter((e) => { const r = e.getBoundingClientRect(); return r.width > 380 && Math.abs(r.width - r.height) < 6; }).map((e) => [e.tagName, e.className, Math.round(e.getBoundingClientRect().width)]));
console.log(JSON.stringify(info.slice(0, 5))); await b.close();
