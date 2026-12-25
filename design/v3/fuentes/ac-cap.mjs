import { chromium, api } from './base.mjs'; import { readFileSync, mkdirSync } from 'node:fs';
const { ids, st } = JSON.parse(readFileSync('../pf-shots/set.json')), B = 'http://localhost:8080', S = +(process.argv[2] ?? 1), O = '../ac-shots/'; mkdirSync(O, { recursive: true });
const b = await chromium.launch();
const one = async (k, width, height) => {
  const ctx = await b.newContext({ storageState: st[0], viewport: { width, height }, deviceScaleFactor: S, isMobile: k === 'm', hasTouch: k === 'm' }), p = await ctx.newPage();
  p.on('pageerror', (e) => console.log(k, 'ERR', e.message)); p.on('console', (m) => m.type() === 'error' && console.log(k, m.text().slice(0, 200)));
  const go = async (u, sel) => { await p.goto(B + u); await p.locator(sel).first().waitFor(); await p.waitForTimeout(500); };
  const shot = (n, full = true) => p.screenshot({ path: `${O}${n}-${k}.png`, fullPage: full });
  await go('/achievements', '.grid'); await shot('logros');
  const open = async (n) => { await p.locator('.line + .grid').getByRole('button', { name: n }).first().click(); await p.locator('.sheet').waitFor(); await p.waitForTimeout(450); };
  await open(/^Ave nocturna/); await shot('reclamar', false); await p.keyboard.press('Escape');
  await open(/^Horas de mesa/); await shot('horas', false); await p.keyboard.press('Escape');
  await open(/^Por la vía rápida/); await shot('rapida', false); await p.keyboard.press('Escape');
  await go(`/friends/${ids[1]}`, '.head h1'); await shot('amiga'); await p.getByRole('button', { name: /^Ver los/ }).click(); await p.waitForTimeout(450); await shot('todos', false);
  await go('/profile', '.head h1'); await shot('mio'); await p.getByRole('button', { name: 'Cambiar' }).click(); await p.waitForTimeout(450); await shot('vitrina', false); await p.keyboard.press('Escape');
  await p.getByRole('button', { name: 'Compartir' }).click(); await p.locator('.sheet img').waitFor(); await p.waitForTimeout(400);
  if (k === 'm') { const src = await p.locator('.sheet img').getAttribute('src'); (await import('node:fs')).writeFileSync(O + 'deed.png', Buffer.from(src.split(',')[1], 'base64')); }
  await go('/', '.xornal'); await shot('inicio');
  await go('/profile/edit', 'h1'); await shot('editar');
};
await Promise.all([one('m', 390, 844), one('pc', 1280, 860)]);
// last, what changes the account
const ctx = await b.newContext({ storageState: st[0], viewport: { width: 390, height: 844 }, deviceScaleFactor: S, isMobile: true, hasTouch: true }), p = await ctx.newPage(); p.on('pageerror', (e) => console.log('ERR', e.message));
await p.goto(B + '/achievements'); await p.locator('.line + .grid').getByRole('button', { name: /^Ave nocturna/ }).click(); await p.locator('.sheet').getByRole('button', { name: 'Reclamar' }).click(); await p.getByRole('button', { name: 'Ponérmela' }).waitFor(); await p.waitForTimeout(500); await p.screenshot({ path: O + 'ponersela-m.png' });
await p.getByRole('button', { name: 'Ponérmela' }).click(); await p.waitForTimeout(400); await p.getByRole('button', { name: /^Reclamar los/ }).click(); await p.locator('.sheet').waitFor(); await p.waitForTimeout(500); await p.screenshot({ path: O + 'premios-m.png' });
await p.goto(B + '/profile'); await p.locator('.head h1').waitFor(); await p.waitForTimeout(400); await p.screenshot({ path: O + 'mio2-m.png' }); await b.close();
