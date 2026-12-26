import { chromium } from './base.mjs'; import { readFileSync } from 'node:fs';
const O = '../pf-shots/', { ids, st } = JSON.parse(readFileSync(O + 'set.json')), B = 'http://localhost:8080', S = +(process.argv[2] ?? 1);
const b = await chromium.launch();
await Promise.all([['m', 390, 844], ['pc', 1280, 860]].map(async ([k, width, height]) => {
  const ctx = await b.newContext({ storageState: st[0], viewport: { width, height }, deviceScaleFactor: S, isMobile: k === 'm', hasTouch: k === 'm' }), p = await ctx.newPage();
  p.on('pageerror', (e) => console.log(k, 'ERR', e.message)); p.on('console', (m) => m.type() === 'error' && console.log(k, m.text().slice(0, 200)));
  const go = async (u, sel) => { await p.goto(B + u); await p.locator(sel).first().waitFor(); await p.waitForTimeout(500); };
  const shot = (n, full = true) => p.screenshot({ path: `${O}${n}-${k}.png`, fullPage: full });
  await go(`/friends/${ids[1]}`, '.head h1'); await shot('amiga');
  await p.getByRole('button', { name: /^Más opciones/ }).click(); await shot('menu', false);
  await go('/profile', '.head h1'); await shot('mio');
  await p.getByRole('button', { name: 'Compartir' }).click(); await p.locator('.sheet img').waitFor(); await p.waitForTimeout(500); await shot('escritura', false);
  if (k === 'm') { const src = await p.locator('.sheet img').getAttribute('src'); (await import('node:fs')).writeFileSync(O + 'deed.png', Buffer.from(src.split(',')[1], 'base64')); }
  await p.keyboard.press('Escape'); await p.getByRole('button', { name: /^Lo ven/ }).click(); await p.waitForTimeout(500); await shot('ven', false);
  await go('/profile/edit', 'h1'); await shot('editar');
  if (k === 'm') { await p.getByRole('button', { name: /^Portada/ }).click(); await p.waitForTimeout(500); await shot('portada', false); }
  await go('/friends', '.people'); await shot('lista', false);
}));
await b.close();
