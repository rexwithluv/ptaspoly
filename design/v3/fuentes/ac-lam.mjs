import { chromium } from './base.mjs'; import { readFileSync, mkdirSync } from 'node:fs';
const O = '../ac-shots/', S = './salida/logros/'; mkdirSync(S, { recursive: true });
const im = (n, w, h) => `<div style="width:${w}px;${h ? `height:${h}px;` : ''}overflow:hidden;margin-top:10px;border:2px solid #1f1a14;border-radius:6px"><img style="width:100%;display:block" src="data:image/png;base64,${readFileSync(O + n + '.png').toString('base64')}"></div>`;
const L = [['1-logros-movil', 390, 'Logros en el móvil', [['La página', 'logros-m', 844], ['Uno por reclamar', 'reclamar-m'], ['El premio, puesto a prueba', 'ponersela-m'], ['Uno con niveles', 'horas-m']]],
  ['2-perfil', 390, 'En el perfil', [['Tu perfil, con tu vitrina', 'mio2-m'], ['Elegir la vitrina', 'vitrina-m'], ['El de una amistad', 'amiga-m', 1040], ['Todos los suyos', 'todos-m']]],
  ['3-ordenador', 860, 'En el ordenador', [['Logros', 'logros-pc', 1040], ['El Inicio, con «Te falta poco»', 'inicio-pc', 780]]],
  ['4-boyberry', 390, 'Los del BoyBerry (solo en local)', [['Los siete', 'bb-familia'], ['Overbooking', 'bb-overbooking'], ['Salir del armario', 'bb-closet'], ['Trakatra', 'bb-trakatra']]]].filter(([n]) => !process.argv[2] || process.argv[2].split(',').includes(n[0]));
const b = await chromium.launch();
await Promise.all(L.map(async ([out, w, h, items]) => { const p = await b.newPage({ deviceScaleFactor: 2, viewport: { width: items.length * (w + 28) + 56, height: 600 } });
  await p.setContent(`<style>body{margin:0;background:#f6eedb;color:#1f1a14;font:700 20px Georgia,serif;padding:28px}h1{font-size:34px;margin:0 0 20px}.r{display:flex;gap:28px;align-items:flex-start}*{box-sizing:border-box}</style><h1>${h}</h1><div class=r>${items.map(([t, n, c]) => `<div>${t}${im(n, w, c)}</div>`).join('')}</div>`);
  await p.waitForTimeout(400); await p.screenshot({ path: S + out + '.png', fullPage: true }); }));
await b.close();
