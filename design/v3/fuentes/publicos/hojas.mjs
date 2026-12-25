// node hojas.mjs <carpeta de capturas>: monta las láminas en esa carpeta
import { createRequire } from 'node:module'; import { writeFileSync } from 'node:fs'; import { resolve } from 'node:path';
const R = new URL('../../../../', import.meta.url).pathname, { chromium } = createRequire(R + 'e2e/')('playwright'), S = resolve(process.argv[2]) + '/', F = `file://${R}frontend/node_modules/@fontsource`;
// [título, texto, columnas]; cada columna, una lista de [captura, ancho, pie]
const H = {
  'tono-1-movil': ['El tono, a la vista', 'Tres etiquetas, siempre con palabras o «+18» y nunca solo con color. Se calculan solas.', [[['t-tableros', 340, '1. Al elegir tablero'], ['t-queda1', 340, '2. «Así queda», con el porqué']], [['t-carcel2', 340, '3. Eliges la casa de la abuela…'], ['t-queda2', 340, '…y pasa a ser para todo el público']], [['t-sala', 340, '4. Antes de unirte con un enlace']]]],
  'tono-2-buscar-y-ajustes': ['Al buscar partida, y para quitar lo +18', 'Sale en cada sala abierta. En Ajustes se puede ocultar.', [[['t-buscar', 390, '5. «Buscar partida»']], [['t-ajustes', 390, '6. Ajustes, «Al jugar»']]]],
  'tono-3-ordenador': ['El tono en el ordenador', '«Nueva partida» completa.', [[['t-pc', 1160, '']]]],
  'practica-1-movil': ['La partida de práctica', 'Un consejo la primera vez que pasa cada cosa, justo encima de los botones.', [[['w-390', 340, '1. Al crear la cuenta']], [['p-tirar', 340, '2. El primer turno']], [['p-comprar', 340, '3. Al caer en una calle libre']], [['p-fin', 340, '4. Al acabar']]]],
  'practica-2-ordenador': ['La práctica en el ordenador', 'El consejo va encima de los botones del turno.', [[['p-pc', 1160, '']]]],
  'portada-1-movil': ['La portada: dos propuestas', 'Lo primero que ve quien llega sin cuenta. Cambia la parte de arriba; el resto es igual.', [[['a-390', 390, 'A. El tablero']], [['b-390', 390, 'B. La plaza']]]],
  'portada-2-ordenador-a': ['Portada A: el tablero', 'En el ordenador.', [[['a-1280', 1160, '']]]],
  'portada-3-ordenador-b': ['Portada B: la plaza', 'En el ordenador.', [[['b-1280', 1160, '']]]]
};
const b = await chromium.launch();
await Promise.all(Object.entries(H).map(async ([n, [t, d, cols]]) => { const w = cols.reduce((a, c) => a + c[0][1] + 4 + 28, 0) - 28 + 64;
  const h = `<meta charset=utf8><style>@import '${F}/abril-fatface/400.css';@import '${F}/alegreya/400.css';@import '${F}/alegreya/700.css';body{margin:0;padding:32px;background:#f6eedb;color:#1c1712;font:20px Alegreya,serif;width:${w - 64}px}h1{font:40px 'Abril Fatface';margin:0}p{margin:6px 0 24px}.r{display:flex;gap:28px;align-items:flex-start}.c{display:grid;gap:22px}figure{margin:0}figcaption{font-weight:700;margin-bottom:8px}.i{border-radius:10px;border:2px solid #1c1712;overflow:hidden;background:#f6edda}img{display:block}</style><h1>${t}</h1><p>${d}</p><div class=r>${cols.map((c) => `<div class=c>${c.map(([i, iw, k]) => `<figure>${k && `<figcaption>${k}</figcaption>`}<div class=i><img src="${i}.png" width="${iw}"></div></figure>`).join('')}</div>`).join('')}</div>`;
  writeFileSync(S + n + '.html', h); const p = await b.newPage({ viewport: { width: Math.max(w, 700), height: 400 }, deviceScaleFactor: 2 }); await p.goto('file://' + S + n + '.html'); await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(300); await p.screenshot({ path: S + n + '.png', fullPage: true }); }));
await b.close();
