// Las dos láminas, con las fotos de fotos.mjs: node lamina.mjs <carpeta>
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
const { chromium } = createRequire(import.meta.url)('playwright');
const dir = process.argv[2];
const img = (n) => `<img src="data:image/png;base64,${readFileSync(`${dir}/${n}.png`).toString('base64')}">`;
const css = `<style>body{margin:0;padding:30px 34px 36px;background:#0e1236;color:#fffaf0;font-family:Georgia,'DejaVu Serif',serif}h1{margin:0 0 20px;font-size:36px}h2{margin:30px 0 14px;font-size:27px}.r{display:grid;grid-template-columns:repeat(3,1fr);gap:20px 26px;align-items:start}b{display:block;font-size:23px}span{display:block;font-size:18px;line-height:1.35;color:#cdd2f2;margin:4px 0 6px}.h{min-height:84px}img{width:100%;display:block}</style>`;
const cell = (n, t, s = '') => `<div><div class="${s ? 'h' : ''}"><b>${t}</b>${s ? `<span>${s}</span>` : ''}</div>${img(n)}</div>`;
const L = {
  'boyberry-idolas-1-dibujos': `<h1>1. Un dibujo para cada ídola</h1>${img('icons')}`,
  'boyberry-idolas-2-elegir': `<h1>2. Cuándo se elige, y quién contesta</h1><div class="r">
    ${cell('first', 'A. Al ir a rezar', 'Lo primero de la confesión. La de siempre ya viene marcada.')}${cell('room', 'B. En la sala', 'Antes de empezar, y todo el mundo ve a quién reza cada cual.')}${cell('wait', 'Mientras tanto, lo que ve el resto', 'Con las dos, sale a quién le rezas.')}</div>
    <h2>Cada una contesta a su manera</h2><div class="r">${cell('mia', 'Mia Skylar')}${cell('badgyal', 'Bad Gyal')}${cell('ariana', 'Ariana Grande')}</div>`
};
const b = await chromium.launch();
for (const [n, html] of Object.entries(L)) {
  const p = await b.newPage({ viewport: { width: 1500, height: 600 } });
  await p.setContent(css + html); await p.screenshot({ path: `${dir}/${n}.png`, fullPage: true });
}
await b.close();
