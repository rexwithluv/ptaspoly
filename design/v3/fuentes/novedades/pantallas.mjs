// node pantallas.mjs <base local> <sesión guardada.json> <carpeta>: todo lo que se ve de «Novedades» con la v3 ya publicada (la lista sale de [Sin publicar])
import { createRequire } from 'node:module'; import { readFileSync, writeFileSync } from 'node:fs';
const R = new URL('../../../../', import.meta.url).pathname, { chromium } = createRequire(R + 'e2e/')('playwright');
const [B, STATE, OUT] = process.argv.slice(2), b = await chromium.launch(), V = 'v3.0.0';
const md = readFileSync(R + 'CHANGELOG.md', 'utf8').split('## [Sin publicar]')[1].split('\n## [')[0].split('### Para quien administra')[0].trim();
for (const [n, w, h] of [['movil', 390, 844], ['pc', 1280, 900]]) {
  const c = await b.newContext({ storageState: STATE, viewport: { width: w, height: h }, deviceScaleFactor: 1.5, locale: 'es-ES', reducedMotion: 'reduce', colorScheme: 'light' }), p = await c.newPage(); p.on('pageerror', (e) => console.error(e.message));
  await p.route('**/api/help/changelog*', async (r) => { const j = await (await r.fetch()).json(); j.versions = [{ version: V, date: '2026-12-27', markdown: md }, ...j.versions.filter((v) => v.version !== V)]; await r.fulfill({ json: j }); });
  await p.route('**/api/me', async (r) => { const j = await (await r.fetch()).json(); await r.fulfill({ json: { ...j, news: [V], legal_pending: [] } }); }); await p.route('**/api/me/news-seen', (r) => r.abort());
  await p.addInitScript(() => { const s = document.createElement('style'); s.textContent = '.toast,.toasts,.push-notice,.seasonal{display:none!important}'; document.addEventListener('DOMContentLoaded', () => document.head.append(s)); });
  await p.goto(B + '/'); await p.locator('aside.news').waitFor(); await p.waitForTimeout(900); await p.screenshot({ path: `${OUT}/${n}-inicio.png` });
  await p.goto(B + '/news'); await p.getByText('Todo lo que cambia').waitFor(); await p.waitForTimeout(700);
  const wide = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth); if (wide > 0) console.log(n, 'se sale', wide);
  const end = await p.locator('details.all').first().boundingBox(); await p.screenshot({ path: `${OUT}/${n}-tarjetas.png`, fullPage: true, clip: { x: 0, y: 0, width: w, height: Math.ceil(end.y + end.height + 20) } });
  const d = p.locator('details.all').first(); await d.locator('> summary').click(); await p.waitForTimeout(300); await p.addStyleTag({ content: '.tabbar,nav.bottom,header.top{position:static!important}' });
  const box = await d.boundingBox(), cuts = await d.locator('h3').evaluateAll((x) => x.map((e) => Math.round(e.getBoundingClientRect().top + scrollY)));
  const top = await p.evaluate(() => scrollY); await p.screenshot({ path: `${OUT}/${n}-lista.png`, fullPage: true }); writeFileSync(`${OUT}/${n}.json`, JSON.stringify({ cuts, end: Math.round(box.y + top + box.height), x: box.x, w: box.width }));
  await p.locator('details.older summary').first().scrollIntoViewIfNeeded(); await p.locator('details.older summary').first().click(); await p.waitForTimeout(300); await p.evaluate(() => scrollTo(0, document.querySelector('details.older').getBoundingClientRect().top + scrollY - 260)); await p.waitForTimeout(200); await p.screenshot({ path: `${OUT}/${n}-anteriores.png` });
  await c.close();
}
await b.close();
