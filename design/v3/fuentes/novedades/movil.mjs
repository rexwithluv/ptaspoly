// node movil.mjs <base local> <sesión guardada.json> <carpeta>: «Novedades» de la v3 en un móvil de 390 × 844, pantalla a pantalla, como se va bajando
import { createRequire } from 'node:module'; import { readFileSync, rmSync, mkdirSync } from 'node:fs';
const R = new URL('../../../../', import.meta.url).pathname, { chromium } = createRequire(R + 'e2e/')('playwright'), [B, STATE, OUT] = process.argv.slice(2), b = await chromium.launch(), V = 'v3.0.0';
rmSync(OUT, { recursive: true, force: true }); mkdirSync(OUT, { recursive: true });
const md = readFileSync(R + 'CHANGELOG.md', 'utf8').split('## [Sin publicar]')[1].split('\n## [')[0].split('### Para quien administra')[0].trim();
const c = await b.newContext({ storageState: STATE, viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2, locale: 'es-ES', reducedMotion: 'reduce', colorScheme: 'light' }), p = await c.newPage();
await p.route('**/api/help/changelog*', async (r) => { const j = await (await r.fetch()).json(); j.versions = [{ version: V, date: '2026-12-27', markdown: md }, ...j.versions.filter((v) => v.version !== V)]; await r.fulfill({ json: j }); });
await p.route('**/api/me', async (r) => { const j = await (await r.fetch()).json(); await r.fulfill({ json: { ...j, news: [V], legal_pending: [], email_verified: true } }); }); await p.route('**/api/me/news-seen', (r) => r.abort());
await p.addInitScript(() => { const s = document.createElement('style'); s.textContent = '.toast,.toasts,.push-notice,.seasonal{display:none!important}'; document.addEventListener('DOMContentLoaded', () => document.head.append(s)); });
let n = 0; const shot = () => p.screenshot({ path: `${OUT}/${String(++n).padStart(2, '0')}.png` });
await p.goto(B + '/'); await p.locator('aside.news').waitFor(); await p.waitForTimeout(800); await shot();
await p.goto(B + '/news'); await p.getByText('Todo lo que cambia').waitFor(); await p.waitForTimeout(700);
const head = await p.evaluate(() => Math.round(document.querySelector('header').getBoundingClientRect().height)), page = 844 - head - 24;
const down = async (to) => { for (let y = 0; ; y += page) { await p.evaluate((v) => scrollTo(0, v), y); await p.waitForTimeout(120); await shot(); if ((await to()) <= 844) break; } };
const bottom = (sel) => async () => p.locator(sel).first().evaluate((e) => e.getBoundingClientRect().bottom);
await down(bottom('details.all')); const cards = n;
const d = p.locator('details.all').first(); await d.locator('summary').click(); await p.waitForTimeout(300);
const from = await d.evaluate((e) => e.getBoundingClientRect().top + scrollY) - head - 8;
for (let y = from; ; y += page) { await p.evaluate((v) => scrollTo(0, v), y); await p.waitForTimeout(120); await shot(); if ((await bottom('details.all')()) <= 844) break; }
const older = p.locator('details.older summary').first(); await older.click(); await p.waitForTimeout(300); await p.evaluate((h) => scrollTo(0, document.querySelector('details.older').getBoundingClientRect().top + scrollY - h - 12), head); await p.waitForTimeout(150); await shot();
console.log(JSON.stringify({ n, cards, wide: await p.evaluate(() => document.documentElement.scrollWidth - innerWidth) })); await b.close();
