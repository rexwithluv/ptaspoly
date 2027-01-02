// Las tres láminas, con las fotos de fotos.mjs: node design/v3/fuentes/vitrina/lamina.mjs <carpeta de las fotos>
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
const { chromium } = createRequire(import.meta.url)('playwright');
const dir = process.argv[2];
const img = (n) => `data:image/png;base64,${readFileSync(`${dir}/${n}.png`).toString('base64')}`;
const L = [
  ['vitrina-1-perfil', '1. La vitrina en su perfil', [['vitrina-hoy', 'Como está hoy', 'Debajo de cada logro pone una cosa distinta, y de distinto largo.'], ['vitrina-a', 'A. Estantería', 'Nombre y puntos de nivel. Al tocar uno, cuenta cómo se consigue.'], ['vitrina-b', 'B. Tres filas', 'Se lee todo sin tocar nada.'], ['vitrina-c', 'C. Estantería y medallero', 'Debajo, el resto en pequeño.']], null],
  ['vitrina-2-todos', '2. Todos sus logros', [['todos-hoy', 'Como está hoy', 'Una ventana con los 31 seguidos, sin grupos.'], ['todos-a', 'A. Página por grupos', 'Igual que la de tus logros. Los secretos, juntos al final.'], ['todos-b', 'B. Ventana por grupos', 'Los mismos grupos sin salir del perfil.'], ['todos-c', 'C. Lista con pestañas', 'Cada grupo en su pestaña, con su explicación.']], null],
  ['vitrina-3-comparar', '3. Comparar con los tuyos', [['comparar-a', 'A. Al tocar un logro', 'Te dice si tú también lo tienes…'], ['comparar-no', 'A. Y si aún no lo tienes', '…y cuánto llevas.'], ['comparar-b', 'B. A la vista', 'Cuántos tenéis en común, y tu ficha en cada uno.'], ['todos-a', 'C. Solo los suyos', 'No se compara nada.']], ['comparar-a', 'comparar-b']]
];
const b = await chromium.launch();
await Promise.all(L.map(async ([file, title, cols, pcs]) => {
  const p = await b.newPage({ viewport: { width: 1800, height: 1000 } });
  const pc = pcs ? cols.filter(([n]) => pcs.includes(n)) : cols;
  await p.setContent(`<style>body{margin:0;padding:34px 40px 40px;background:#fff;color:#1f1a14;font-family:Georgia,'DejaVu Serif',serif}h1{margin:0 0 20px;font-size:40px}h2{margin:34px 0 14px;font-size:28px}
   .r{display:grid;gap:26px 32px}.m{grid-template-columns:repeat(4,1fr)}.p{grid-template-columns:1fr 1fr}b{display:block;font-size:24px}.m span{display:block;font-size:18px;line-height:1.3;min-height:50px;margin:3px 0 10px}.p b{margin-bottom:8px;font-size:22px}img{width:100%;display:block;border:2px solid #1f1a14;border-radius:8px;box-sizing:border-box}</style>
   <h1>${title}</h1><div class="r m">${cols.map(([n, t, s]) => `<div><b>${t}</b><span>${s}</span><img src="${img(n + '-movil')}"></div>`).join('')}</div>
   <h2>En el ordenador</h2><div class="r p">${pc.map(([n, t]) => `<div><b>${t}</b><img src="${img(n + '-pc')}"></div>`).join('')}</div>`);
  await p.screenshot({ path: `${dir}/${file}.png`, fullPage: true });
}));
await b.close();
