// node captura.mjs <base local> <código de invitación> <salida sin extensión>: «Novedades» con la v3 ya publicada (la lista sale de [Sin publicar])
import { createRequire } from 'node:module'; import { readFileSync } from 'node:fs';
const R = new URL('../../../../', import.meta.url).pathname, { chromium } = createRequire(R + 'e2e/')('playwright');
const [B, code, out] = process.argv.slice(2), b = await chromium.launch();
const c = await b.newContext({ viewport: { width: 390, height: 780 }, deviceScaleFactor: 2, locale: 'es-ES', reducedMotion: 'reduce', colorScheme: 'light' }), p = await c.newPage(); p.on('pageerror', (e) => console.error(e.message));
const md = readFileSync(R + 'CHANGELOG.md', 'utf8').split('## [Sin publicar]')[1].split('\n## [')[0].split('### Para quien administra')[0].trim();
await p.route('**/api/help/changelog*', async (r) => { const j = await (await r.fetch()).json(); j.versions = [{ version: 'v3.0.0', date: '2027-01-02', markdown: md }, ...j.versions.filter((v) => v.version !== 'v3.0.0')]; await r.fulfill({ json: j }); });
await p.goto(`${B}/invite/${code}`); await p.getByLabel('Nombre visible').fill('Uxía'); await p.getByLabel('Correo electrónico').fill(`nov${Date.now()}@example.com`); await p.getByLabel('Contraseña').fill('una frase bastante larga'); for (const x of await p.getByRole('checkbox').all()) await x.check(); await p.getByRole('button', { name: 'Crear cuenta' }).click(); await p.waitForURL(/welcome/);
for (const [n, w, h] of [['movil', 390, 780], ['pc', 1280, 900]]) {
  await p.setViewportSize({ width: w, height: h }); await p.goto(B + '/news'); await p.getByText('Todo lo que cambia').waitFor(); await p.waitForTimeout(700);
  const wide = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth); if (wide > 0) console.log(n, 'se sale', wide);
  const end = await p.locator('details.all').first().boundingBox();
  await p.screenshot({ path: `${out}-${n}.png`, fullPage: true, clip: { x: 0, y: 0, width: w, height: Math.ceil(end.y + end.height + 24) } });
}
await b.close();
