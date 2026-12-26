import { chromium } from './base.mjs'; import { readFileSync } from 'node:fs';
const O = '../pf-shots/', S = './salida/perfil/';
const im = (n, w) => `<img style="width:${w}px" src="data:image/png;base64,${readFileSync(O + n + '.png').toString('base64')}">`;
const b = await chromium.launch();
for (const [out, w, h, items] of [['1-movil', 390, 'En el móvil', [['El perfil de una amistad', 'amiga-m'], ['El tuyo', 'mio-m'], ['Compartir', 'escritura-m'], ['Lo que ven', 'ven-m'], ['Elegir portada', 'portada-m']]], ['2-ordenador', 900, 'En el ordenador', [['El perfil de una amistad', 'amiga-pc'], ['Editar el tuyo, con vista previa', 'editar-pc']]]]) {
  const p = await b.newPage({ deviceScaleFactor: 2, viewport: { width: items.length * (w + 28) + 56, height: 600 } });
  await p.setContent(`<style>body{margin:0;background:#f6eedb;color:#1f1a14;font:700 20px Georgia,serif;padding:28px}h1{font-size:34px;margin:0 0 20px}.r{display:flex;gap:28px;align-items:flex-start}img{display:block;margin-top:10px;border:2px solid #1f1a14;border-radius:6px;box-sizing:border-box}</style><h1>${h}</h1><div class=r>${items.map(([t, n]) => `<div>${t}${im(n, w)}</div>`).join('')}</div>`);
  await p.waitForTimeout(400); await p.screenshot({ path: S + out + '.png', fullPage: true });
}
await b.close();
