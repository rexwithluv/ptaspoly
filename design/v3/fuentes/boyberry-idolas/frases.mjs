// Todas las frases de las ídolas, leídas de la app (es.ts y el sprite): node frases.mjs <carpeta de salida>
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
const { chromium } = createRequire(import.meta.url)('playwright');
const src = new URL('../../../../frontend/src/lib/', import.meta.url);
const es = readFileSync(new URL('i18n/es.ts', src), 'utf8'), sprite = readFileSync(new URL('icons/IconSprite.svelte', src), 'utf8');
const lines = (re) => [...es.matchAll(re)].map((m) => m[1]);
const own = (id, k) => lines(new RegExp(`'idol\\.${id}\\.${k}\\.\\d': '(.+)',`, 'g'));
const gaga2 = (k) => lines(new RegExp(`'pray\\.two\\.${k}\\.[a-z]+@boyberry': '(«.+»)',`, 'g'));
const icon = (id) => `<svg viewBox="0 0 24 24">${sprite.match(new RegExp(`<symbol id="i-${id}"[^>]*>([\\s\\S]*?)</symbol>`))[1]}</svg>`;
const idols = [['badgyal', 'Bad Gyal', 'BG'], ['ariana', 'Ariana Grande', 'AG'], ['gaga', 'Lady Gaga', 'LG']];
const groups = [['heard', 'Te escucha'], ['silent', 'No te escucha'], ['two_heard', 'Solo quedáis dos, y te escucha'], ['two_silent', 'Solo quedáis dos, y no te escucha']];
let total = 0;
const column = ([id, name, code]) => {
  let n = 0;
  return `<section><header>${icon(id)}<h2>${name}</h2></header>${groups.map(([k, title]) => {
    const said = id === 'gaga' && k.startsWith('two_') ? gaga2(k.slice(4)) : own(id, k);
    total += said.length;
    return `<h3 class="${k.includes('heard') ? 'yes' : 'no'}">${title}</h3><ul>${said.map((s) => `<li><b>${code}${++n}</b><span>${s}</span></li>`).join('')}</ul>`;
  }).join('')}</section>`;
};
const html = idols.map(column).join('');
const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1500, height: 700 }, deviceScaleFactor: 1.2 });
await p.setContent(`<style>
:root{--icon-sw:1.7;--icon-fill:rgb(255 255 255/.16);--icon-2:#ff5fa2}
body{margin:0;padding:30px;background:#0e1236;color:#fffaf0;font:22px/1.34 Georgia,'DejaVu Serif',serif}
h1{margin:0 0 20px;font-size:36px}main{display:grid;grid-template-columns:repeat(3,1fr);gap:22px;align-items:start}
section{background:#1a1f5c;border:2px solid #4a55b8;border-radius:10px;padding:18px 20px 22px}
header{display:flex;align-items:center;gap:14px}svg{width:76px;height:76px}h2{margin:0;font-size:32px}
h3{margin:18px 0 8px;padding-left:10px;border-left:5px solid #c0f01f;font:700 20px/1.3 'DejaVu Sans',sans-serif}h3.no{border-color:#ff5fa2}
ul{list-style:none;margin:0;padding:0;display:grid;gap:10px}li{display:grid;grid-template-columns:58px 1fr;gap:8px}
b{font:700 18px/1.6 'DejaVu Sans',sans-serif;color:#c0f01f}</style><h1>Lo que te contesta cada ídola</h1><main>${html}</main>`);
await p.screenshot({ path: `${process.argv[2]}/frases.png`, fullPage: true });
console.log(`${total} frases`);
await b.close();
