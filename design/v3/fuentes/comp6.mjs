import { chromium, D } from './base.mjs'; import { writeFileSync, readFileSync, mkdirSync } from 'node:fs';
import { F } from './logros.mjs'; import { icon, IC, raw } from './icl.mjs'; import { K, berry } from './marca.mjs'; import { mora, door, pz, PZN } from './dib.mjs'; import { SQ, G, C, VZ } from './bbtext.mjs';
const c3 = readFileSync('./comp3.mjs', 'utf8'), c0 = readFileSync('./comp.mjs', 'utf8');
const css0 = eval('(F)=>' + c0.match(/const css = (`[\s\S]*?`);/)[1])('file://../../../frontend/node_modules/@fontsource'), css1 = eval('(css0)=>' + c3.match(/const css = (css0 \+ `[\s\S]*?`);/)[1])(css0);
const O = './salida/lamina-v3-ronda5/'; mkdirSync(O, { recursive: true });
const mk = (l = []) => l.map(([n, y]) => `<i class="mk" style="top:${y}%">${n}</i>`).join('');
const f = (s, w, t, o = {}) => `<figure style="width:${w}px">${t ? `<figcaption>${t}</figcaption>` : ''}${o.d ? `<p class="d">${o.d}</p>` : ''}<div class="wr"><div class="im"><img src="file://${D}m/${s}.png" style="width:${w}px"></div>${mk(o.marks)}</div></figure>`;
const row = (...x) => `<div class="row">${x.join('')}</div>`, h2 = (t, d = '') => `<h2>${t}</h2>${d ? `<p>${d}</p>` : ''}`, key = (l) => `<ol class="key">${l.map((x) => `<li><div>${x}</div></li>`).join('')}</ol>`;
let k = 0; const fam = F.map(([t, l]) => `<div class="gr"><h3>${t}</h3><ul>${l.map(([, n, d, lv, fl]) => `<li><i class="n">${++k}</i><div><b>${n}</b>${fl === 'v' ? '<span class="tag au">Desde la v3</span>' : ''}<span class="gl no">${d}</span></div><u>${lv ?? ''}</u></li>`).join('')}</ul></div>`);
const col = (l) => `<div>${l.join('')}</div>`;
const cards = (l, L) => `<ul class="cards">${l.map(([e, g], i) => `<li><i class="n">${L}${i + 1}b</i><div><b>${e}</b><span class="gl">${g}</span></div></li>`).join('')}</ul>`;
const pick = (t, i, d) => `<div class="pick">${i}<div><b>${t}</b><span>${d}</span></div></div>`;
const all = F.flatMap(([t, l]) => l).map((x, i) => [i, ...x]), se = (h) => `<span class="se">${h}</span>`;
const cell = ([i, , n, d, lv, fl]) => `<div>${se(icon(i, 58))}<div><b><i class="n">${i + 1}</i>${n}</b><span>${d}</span>${lv ? `<u>${lv}</u>` : ''}${fl === 'v' ? '<span class="tag au">Desde la v3</span>' : fl === 'n' ? '<span class="tag nw">Nuevo</span>' : fl === 'c' ? '<span class="tag nw">Cambia</span>' : ''}</div></div>`;
let z = 0; const fam2 = F.map(([t, l]) => `<div class="fm"><h2>${t}</h2><div class="lg">${l.map(() => cell(all[z++])).join('')}</div></div>`), by = (n) => cell(all.find((x) => x[2] === n));
const op = (k, t, d) => `<div>${se(raw(k, 92))}<b>${t}</b><span>${d}</span></div>`;
const ID = [
 ['En la partida', [
  ['goose', 'De oca en oca', 'Cae en tres transportes en la misma vuelta', '', 'En 1 de cada 13 partidas'],
  ['twodice', 'Parejitas', 'Saca los seis dobles, del 1-1 al 6-6, en la misma partida', '', 'En 1 de cada 10 partidas'],
  ['broom', 'Ni un peso', 'Da una vuelta entera sin pagar nada, de la ronda 10 en adelante'],
  ['eye', 'Solo mirando', 'Cae en Cruising de paso', '5 · 25 veces'],
  ['idcard', 'Carné de la casa', 'Sal de Cruising con una carta'],
  ['hearth', 'Fogar, doce fogar', 'Cae en una calle tuya que tenga iglesia']]],
 ['Dinero y tratos', [
  ['beer', 'Esta ronda la pago yo', 'Paga alquiler a toda la mesa en la misma vuelta, siendo cuatro o más'],
  ['wallet', 'Ay, la cartera', 'Paga 1.000 ptas o más de una sola vez'],
  ['fishoff', 'Cachis', 'Pierde una subasta por 10 ptas o menos'],
  ['boomerang', 'Boomerang', 'Recupera en un trato una calle que ya habías dado'],
  ['forsale', 'Se vende iglesia', 'Vende una iglesia para poder pagar']]],
 ['Ganar', [
  ['cactus', 'Minimalista', 'Gana sin levantar ni una casiña'],
  ['comeback', 'Remontada', 'Gana después de ir por detrás de toda la mesa en la ronda 10', '', '', 'v'],
  ['cabinet', 'Vitrina llena', 'Consigue logros', 'la mitad · todos']]],
 ['En el BoyBerry', [
  ['maze', 'Perderse en el laberinto', 'Falla los tres intentos de salir de Cruising'],
  ['route', 'La ruta completa', 'Cae en Taquillas, el laberinto, el cuarto oscuro y la cama redonda en la misma partida']]],
 ['Secretos', [
  ['blackcat', 'Martes y trece', 'Juega un martes 13'],
  ['lotto', 'El Gordo', 'Cobra con una carta el 22 de diciembre'],
  ['pumpkin', 'Samaín', 'Juega la noche del 31 de octubre'],
  ['butterfly', 'Capicúa', 'Termina un turno con cuatro cifras capicúas, como 1.221 ptas', '', '', 'v']]]];
let y = 0;
const S = {
  '1-ideas': [940, 'Veinte ideas de logros', `<p>Dime los números que te gusten. Ninguno está en la lista todavía.</p>` + ID.map(([t, l]) => `<div class="fm"><h2>${t}</h2><div class="lg">${l.map(([i, n, d, lv, o, fl]) => `<div>${se(raw(i, 58))}<div><b><i class="n">${++y}</i>${n}</b><span>${d}</span>${lv ? `<u>${lv}</u>` : ''}${o ? `<u class="od">${o}</u>` : ''}${fl ? '<span class="tag au">Desde la v3</span>' : ''}</div></div>`).join('')}</div></div>`).join('')],
  '2-reclamar': [940, 'Reclamar un logro', row(f('r1', 418, '1. Te avisa', { d: 'Los que tienes por reclamar salen arriba y con un punto. Tocas uno y se abre.' }), f('r2', 418, '2. Lo reclamas', { d: 'Ves qué hiciste y qué te llevas antes de pulsar.' })) + row(f('r3', 418, '3. Te lo pones', { d: 'O lo guardas y te lo pones otro día desde tu perfil.' }), f('r4', 418, 'Si aún no lo tienes', { d: 'Ves cuánto te falta y qué premio espera.' })) +
    key(['<b>Todos se reclaman.</b> Todos dan su sello para la vitrina, y algunos además un premio.', '<b>No caducan.</b> Lo que no reclames hoy te sigue esperando.', '<b>Con la v3 llegarán muchos de golpe,</b> por las partidas que ya jugaste. Para eso está el botón de reclamarlos todos.', '<b>Solo apariencia.</b> Ningún premio da ventaja en la partida.'])],
  '3-premios': [1004, 'Los premios', `<p>Dieciocho para empezar. Debajo de cada uno, el logro que lo da.</p><div class="im" style="margin-top:18px"><img src="file://${D}m/rg.png" style="width:940px;display:block"></div>`]
};
const css = css1 + `.fm h2{margin-bottom:6px}.lg{display:grid;grid-template-columns:1fr 1fr;gap:0 34px}.lg>div{display:grid;grid-template-columns:92px 1fr;gap:16px;align-items:center;padding:14px 0;border-top:1px solid #d8c796;line-height:1.25}.lg b{display:block;font-size:22px}.lg b .n{display:inline-grid;margin-right:8px;vertical-align:2px;width:auto;min-width:34px}.lg span{font-size:19px;color:#5d5042}.lg u{display:block;text-decoration:none;font-weight:700;font-size:18px}.lg .tag{display:table;margin:5px 0 0;font-size:16px;color:inherit}.lg .tag.nw{background:#1f1a14;color:#fffaf0;border:0;padding:3px 9px;border-radius:4px}.lg.one{grid-template-columns:1fr}.lg u.od{font-weight:400;color:#5d5042}.op3{display:grid;grid-template-columns:repeat(3,1fr);gap:24px;text-align:center;margin-top:18px}.op3>div{display:grid;justify-items:center;gap:4px}.op3 b{font-size:22px;margin-top:8px}.op3 span{color:#5d5042;font-size:19px;line-height:1.25}.lg .se,.op3 .se{color:#1f1a14}.op3>div{align-content:start}.op3 .se{width:140px;height:140px}.se{width:90px;height:90px;border-radius:50%;border:2.5px solid #1f1a14;box-shadow:inset 0 0 0 4px #fffaf0,inset 0 0 0 5.500px #b98a2e;background:#fff6e0;display:grid;place-items:center;color:#1f1a14}:root{--icon-fill:#efe0b6;--icon-2:#8c1c2c;--icon-sw:1.6}
.logo{display:flex;gap:36px;align-items:center;justify-content:center;background:${K.navy};border-radius:8px;padding:34px 20px;margin-top:14px}.cap{margin:8px 0 18px!important}.sws{display:grid;grid-template-columns:repeat(5,1fr);gap:14px}.sws div{display:grid;gap:2px;font-size:18px}.sws i{height:84px;border:2px solid #1f1a14;border-radius:6px;margin-bottom:6px}.sws b{font-size:20px}.sws code{font-size:17px}.sws span{color:#5d5042;line-height:1.25}.two2{display:grid;grid-template-columns:1fr 1fr;gap:28px;margin-top:26px}.two2 b{font-size:22px}.two2 p{margin:4px 0 10px}.dr{display:flex;gap:26px;align-items:center}.opt{margin-top:22px}.opt h3{margin:0;font-size:26px}.opt p{margin:2px 0 12px}.opt img{display:block}`;
const b = await chromium.launch(); await Promise.all(Object.entries(S).map(async ([n, [w, t, h]]) => {
  writeFileSync(D + 'r5-' + n + '.html', `<!doctype html><meta charset=utf-8><style>${css}</style><h1>${t}</h1>${h}`);
  const p = await b.newPage({ viewport: { width: w, height: 800 }, deviceScaleFactor: 1.6 }); await p.goto('file://' + D + 'r5-' + n + '.html'); await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(300); console.log(n, await p.evaluate(() => [document.documentElement.scrollWidth - innerWidth, document.documentElement.scrollHeight, [...document.images].filter((i) => !i.naturalWidth).length])); await p.screenshot({ path: O + n + '.png', fullPage: true });
})); await b.close();
