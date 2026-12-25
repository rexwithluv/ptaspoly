import { PZ } from './dibx.mjs'; import { createRequire } from 'node:module'; import { writeFileSync } from 'node:fs';
const { chromium } = createRequire('../../../e2e/')('playwright');
const ID = { Mora: 'berry', Abanico: 'fan', 'Bola de espejos': 'mirrorball', Cóctel: 'cocktail', Antifaz: 'mask', Labios: 'lips', Candado: 'padlock', Berenjena: 'aubergine', Melocotón: 'peach', Salpicadura: 'splash', Tacón: 'heel' };
const b = await chromium.launch(), p = await b.newPage();
const out = {};
for (const [n, f] of Object.entries(PZ)) {
  await p.setContent(`<svg id="s" width="48" height="48" viewBox="0 0 48 48">${f('#c0ffee')}</svg>`);
  out[ID[n]] = await p.evaluate(() => {
    const s = document.getElementById('s'), r = [];
    const at = (e, a) => { for (let x = e; x && x !== s; x = x.parentElement) if (x.hasAttribute(a)) return x.getAttribute(a); return null; };
    const num = (e, a) => +(e.getAttribute(a) ?? 0), f = (v) => String(+v.toFixed(2));
    const col = (c, d) => c === null ? d : c === 'none' ? '' : c === '#c0ffee' ? 'disc' : 'ink';
    for (const e of s.querySelectorAll('path,circle,ellipse,rect')) {
      let d;
      if (e.tagName === 'path') d = e.getAttribute('d').replace(/(\d*\.\d+)/g, (m) => String(+(+m).toFixed(2)).replace(/^0\./, '.'));
      else if (e.tagName === 'rect') { const [x, y, w, h, q] = ['x', 'y', 'width', 'height', 'rx'].map((a) => num(e, a)); d = `M${x + q} ${y}H${x + w - q}a${q} ${q} 0 0 1 ${q} ${q}V${y + h - q}a${q} ${q} 0 0 1-${q} ${q}H${x + q}a${q} ${q} 0 0 1-${q}-${q}V${y + q}a${q} ${q} 0 0 1 ${q}-${q}z`; }
      else { const rx = num(e, 'r') || num(e, 'rx'), ry = num(e, 'r') || num(e, 'ry'), cx = num(e, 'cx'), cy = num(e, 'cy'); d = `M${f(cx - rx)} ${f(cy)}a${f(rx)} ${f(ry)} 0 1 0 ${f(2 * rx)} 0a${f(rx)} ${f(ry)} 0 1 0 ${f(-2 * rx)} 0z`; }
      const m = s.getCTM().inverse().multiply(e.getCTM()), id = [1, 0, 0, 1, 0, 0].every((v, i) => Math.abs([m.a, m.b, m.c, m.d, m.e, m.f][i] - v) < 1e-6);
      const stroke = col(at(e, 'stroke'), '');
      const row = [d, col(at(e, 'fill'), 'ink'), stroke, stroke ? +(+(at(e, 'stroke-width') ?? 1)).toFixed(2) : 0];
      if (!id) row.push(`matrix(${[m.a, m.b, m.c, m.d, m.e, m.f].map((v) => +v.toFixed(3)).join(' ')})`);
      r.push(row);
    }
    return r;
  });
}
await b.close();
let t = `/*
 * The tokens only one board has: same disc and halo as the usual ones (Piece.svelte), with a light
 * drawing. Which board has which, and the colour of each, is said by the server
 * (backend/src/ptaspoly_api/services/pieces.py): they are never offered in the profile.
 * Each glyph lives in a 48×48 box, as a list of layers drawn in order: the path, its fill and its
 * stroke ('ink' the drawing, 'disc' the token's colour, '' none), the stroke's width and, if any,
 * a transform.
 */
type Paint = 'ink' | 'disc' | '';
export type BoardLayer = [d: string, fill: Paint, stroke: Paint, width: number, transform?: string];

export const BOARD_PIECES: Record<string, BoardLayer[]> = {
`;
t += Object.entries(out).map(([k, l]) => `  ${k}: [\n${l.map((r) => `    [${r.map((v) => typeof v === 'number' ? v : `'${v}'`).join(', ')}]`).join(',\n')}\n  ]`).join(',\n') + '\n};\n';
writeFileSync('../wt-boy/frontend/src/lib/board-pieces.ts', t); console.log(t.length);
