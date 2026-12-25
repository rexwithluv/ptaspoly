import { chromium } from 'playwright'; import AxeBuilder from '@axe-core/playwright'; import { readFileSync } from 'node:fs';
const S = JSON.parse(readFileSync('/tmp/claude-0/s/067328255147/scratchpad/r/bb-shots/set.json')), B = 'http://localhost:8080', b = await chromium.launch(); let bad = 0;
await Promise.all([[1280, 900], [390, 844]].map(async ([width, height]) => {
  const ctx = await b.newContext({ storageState: S.st[0], viewport: { width, height }, locale: 'es-ES', reducedMotion: 'reduce' }), p = await ctx.newPage();
  for (const [k, u, f] of [...['Jugadoras', 'Propiedades', 'Tratos', 'Chat', 'Historial'].map((n) => [n, `/games/${S.gid}`, async () => { const t = p.getByRole('tab', { name: n }); if (await t.count() && await t.isVisible()) await t.click(); if (n === 'Tratos') await p.getByRole('button', { name: /Proponer/ }).click().catch(() => {}); }]),
    ['casilla', `/games/${S.gid}`, () => p.locator('.sq').nth(16).click()], ['sala', `/games/${S.lobby}`], ['ficha', `/games/${S.lobby}`, () => p.getByRole('button', { name: /^Cambiar ficha/ }).click()], ['compartir', `/games/${S.lobby}`, () => p.getByRole('button', { name: 'Compartir enlace' }).click()]]) {
    await p.goto(B + u); await p.waitForSelector(u.includes(S.gid) ? '.board' : '.mini'); await p.waitForTimeout(500); await f?.(); await p.waitForTimeout(600);
    for (const c of ['normal', 'more']) { await p.evaluate((c) => { document.documentElement.dataset.contrast = c; }, c); await p.waitForTimeout(250);
      const r = await new AxeBuilder({ page: p }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
      for (const v of r.violations) { bad++; console.log(k, width, c, v.id, v.nodes.slice(0, 3).map((n) => n.target.join(' ') + ' ' + (n.any[0]?.message ?? '').slice(0, 130)).join('\n   ')); } }
  }
}));
console.log('fallos', bad); await b.close();
