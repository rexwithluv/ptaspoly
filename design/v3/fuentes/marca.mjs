import { readFileSync } from 'node:fs'; const W = JSON.parse(readFileSync('./word.json'));
export const K = { navy: '#141a46', lime: '#c0ed21', pink: '#fd0274', sky: '#03b4d9', gold: '#ffb800' };
const [x0, y0, x1, y1] = W.b;
export const word = (w, a = `fill="${K.lime}"`, m = 20) => `<svg width="${w}" viewBox="${x0 - m} ${y0 - m} ${x1 - x0 + 2 * m} ${y1 - y0 + 2 * m}" style="overflow:visible;display:block"><path d="${W.d}" ${a}/></svg>`;
const D = [[34, 34], [50, 30], [66, 35], [26, 50], [42, 47], [58, 48], [74, 52], [31, 66], [48, 64], [65, 67], [40, 81], [56, 82], [49, 96]];
// own berry: line drawing with the colour slightly off register
export const berry = (s, line, fill = K.pink, leaf = 'none') => `<svg width="${s}" height="${s * 1.15}" viewBox="0 0 104 120" style="display:block;overflow:visible"><g fill="${fill}">${D.map(([x, y]) => `<circle cx="${x + 5}" cy="${y + 5}" r="10.500"/>`).join('')}</g><g fill="none" stroke="${line}" stroke-width="3.200" stroke-linejoin="round" stroke-linecap="round">${D.map(([x, y]) => `<circle cx="${x}" cy="${y}" r="9.500"/>`).join('')}<path d="M50 20Q36 22 28 8q16-3 22 10Q50 4 62-4q6 12-4 22 12-8 24 0-10 10-24 6z" fill="${leaf}"/><path d="M88 14l8-6M92 26l10-1M78 2l3-9"/><circle cx="8" cy="78" r="4"/></g></svg>`;
