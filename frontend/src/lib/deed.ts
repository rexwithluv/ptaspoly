/*
 * Your deed (v3): your profile as a picture, to send or keep. Drawn on this device, only of
 * yourself and only with what your friends can see. Always on the paper of the Tradicional theme:
 * it is a title deed, wherever it ends up.
 */
import { APP_NAME } from './brand';
import { nameOf } from './achievements';
import { ICON_OF, MEDAL_ICONS } from './icons/medals';
import { DARK, LIGHT, parseDots, PIECE_GLYPHS, pieceInk } from './components/Piece.svelte';
import { t } from './i18n/index.svelte';
import { coverColor, deedRows, type Profile } from './profile';

const W = 1080;
const PAPER = '#f6eedb', INK = DARK, SOFT = '#4d4236';
const DISPLAY = '"Abril Fatface", Georgia, serif', TEXT = 'Alegreya, Georgia, serif', LABEL = 'Oswald, "Arial Narrow", sans-serif';

function token(c: CanvasRenderingContext2D, piece: string, color: string, cx: number, cy: number, size: number) {
  const ink = pieceInk(color);
  const disc = (r: number, fill: string) => { c.beginPath(); c.arc(16, 16, r, 0, Math.PI * 2); c.fillStyle = fill; c.fill(); };
  c.save();
  c.translate(cx - size / 2, cy - size / 2);
  c.scale(size / 32, size / 32);
  disc(16.4, INK); disc(15.6, LIGHT); disc(14.2, color);
  c.translate(4, 4);
  c.lineCap = c.lineJoin = 'round';
  for (const [role, d] of PIECE_GLYPHS[piece]?.L ?? []) {
    if (role === 'dot') {
      c.fillStyle = color;
      for (const [x, y, r] of parseDots(d)) { c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fill(); }
      continue;
    }
    const path = new Path2D(d);
    if (role === 'body' || role === 'part' || role === 'hole') { c.fillStyle = role === 'hole' ? color : ink; c.fill(path); }
    if (role === 'hole') continue;
    c.strokeStyle = role === 'body' || role === 'line' ? ink : color;
    c.lineWidth = { body: 1, part: 1, line: 2, thick: 2.2, thin: 1.1, cut: 1.6 }[role];
    c.stroke(path);
  }
  c.restore();
}

/** the medals of the showcase, unless they are hidden; a secret one keeps its secret outside too */
const medalsOf = (p: Profile) => (p.medals && !p.hidden.includes('medals') ? p.medals.showcase.map((m) => ({ key: m.secret ? null : m.key, name: m.key && !m.secret ? nameOf(m.key) : t('showcase.secret') })) : []);

/** an achievement's drawing as a picture for the canvas; null if this browser will not */
async function drawing(key: string, size: number): Promise<HTMLImageElement | null> {
  const icon = ICON_OF[key];
  const own = MEDAL_ICONS[icon];
  const inner = own ? `<g fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${own}</g>` : document.getElementById(`i-${icon}`)?.innerHTML;
  if (!inner) return null;
  const img = new Image(size, size);
  img.src = `data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="${size}" height="${size}" style="color:${INK};--icon-sw:1.6;--icon-2:#8c1c2c;--icon-fill:#fff3d0;--surface:${LIGHT}">${inner}</svg>`)}`;
  return img.decode().then(() => img, () => null);
}

/** the text in lines no wider than `max`; a word that does not fit by itself is cut */
export function wrap(text: string, max: number, width: (s: string) => number): string[] {
  const lines: string[] = [];
  let line = '';
  for (let word of text.split(/\s+/).filter(Boolean)) {
    if (line && width(`${line} ${word}`) <= max) { line += ` ${word}`; continue; }
    if (line) lines.push(line);
    while (width(word) > max && word.length > 1) {
      let n = word.length - 1;
      while (n > 1 && width(word.slice(0, n)) > max) n--;
      lines.push(word.slice(0, n));
      word = word.slice(n);
    }
    line = word;
  }
  return line ? [...lines, line] : lines;
}

/** what the picture says, for whoever cannot see it */
export function deedText(p: Profile): string {
  const rows = p.numbers && !p.hidden.includes('numbers') ? deedRows(p.numbers) : [];
  return [t('my_deed.of', { name: p.person.name }), p.person.motto ? `«${p.person.motto}»` : '', ...rows.map((r) => `${r.label}: ${r.value}`), ...medalsOf(p).map((m) => m.name)].filter(Boolean).join('. ');
}

export async function drawDeed(p: Profile, site: string): Promise<{ blob: Blob; preview: string }> {
  await Promise.all([`90px ${DISPLAY}`, `40px ${TEXT}`, `italic 40px ${TEXT}`, `600 38px ${TEXT}`, `600 40px ${LABEL}`].map((f) => document.fonts.load(f).catch(() => [])));
  const { person } = p;
  const rows = p.numbers && !p.hidden.includes('numbers') ? deedRows(p.numbers) : [];
  const canvas = document.createElement('canvas');
  const c = canvas.getContext('2d')!;
  const measure = (font: string) => (s: string) => { c.font = font; return c.measureText(s).width; };
  const MOTTO = `italic 46px ${TEXT}`;
  const motto = person.motto ? wrap(`«${person.motto}»`, W - 220, measure(MOTTO)) : [];
  const NAME = `600 38px ${TEXT}`;
  const medals = await Promise.all(medalsOf(p).map(async (m) => ({ lines: wrap(m.name, 280, measure(NAME)), icon: m.key ? await drawing(m.key, 92) : null })));
  const MEDALS = medals.length ? 230 + 44 * Math.max(...medals.map((m) => m.lines.length)) : 0;
  const HEAD = 620, ROW = 92;
  const H = 60 + HEAD + (motto.length ? 50 + motto.length * 58 : 0) + (rows.length ? 40 + rows.length * ROW : 0) + MEDALS + 160;
  canvas.width = W;
  canvas.height = H;

  const text = (s: string, x: number, y: number, font: string, fill: string, align: CanvasTextAlign = 'center', track = 0) => {
    c.font = font; c.fillStyle = fill; c.textAlign = align; c.textBaseline = 'alphabetic';
    if ('letterSpacing' in c) c.letterSpacing = `${track}px`;
    c.fillText(s, x, y);
    if ('letterSpacing' in c) c.letterSpacing = '0px';
  };
  /** the largest size, from `size` down, at which it fits */
  const fit = (s: string, size: number, font: (n: number) => string, max: number) => {
    while (size > 26 && measure(font(size))(s) > max) size -= 2;
    return font(size);
  };

  c.fillStyle = PAPER; c.fillRect(0, 0, W, H);
  c.strokeStyle = INK; c.lineWidth = 6; c.strokeRect(27, 27, W - 54, H - 54);
  c.fillStyle = coverColor(person.color); c.fillRect(60, 60, W - 120, HEAD);
  c.lineWidth = 5; c.strokeRect(60, 60, W - 120, HEAD);
  text(t('my_deed.head').toLocaleUpperCase(), W / 2, 134, `600 40px ${LABEL}`, LIGHT, 'center', 5);
  token(c, person.piece, person.color, W / 2, 300, 230);
  text(person.name, W / 2, 536, fit(person.name, 108, (n) => `${n}px ${DISPLAY}`, W - 200), LIGHT);
  const sub = [person.username ? `@${person.username}` : '', person.pronouns ?? ''].filter(Boolean).join(' · ');
  if (sub) text(sub, W / 2, 618, fit(sub, 46, (n) => `${n}px ${TEXT}`, W - 200), LIGHT);

  let y = 60 + HEAD;
  if (motto.length) {
    y += 40;
    for (const line of motto) text(line, W / 2, (y += 58), MOTTO, INK);
    y += 10;
  }
  if (rows.length) {
    y += 40;
    for (const { label, value } of rows) {
      y += ROW;
      const base = y - 26;
      const left = `46px ${TEXT}`;
      text(label, 84, base, left, INK, 'left');
      const from = 84 + measure(left)(label) + 18;
      const right = fit(value, 48, (n) => `600 ${n}px ${LABEL}`, W - 84 - from - 60);
      text(value, W - 84, base, right, INK, 'right');
      const to = W - 84 - measure(right)(value) - 18;
      c.fillStyle = SOFT;
      for (let x = from; x < to; x += 13) { c.beginPath(); c.arc(x, base - 4, 2.4, 0, Math.PI * 2); c.fill(); }
    }
  }
  medals.forEach((m, i) => {
    const cx = W / 2 + (i - (medals.length - 1) / 2) * 316, cy = y + 130;
    for (const [r, fill] of [[80, INK], [76, '#efd9a0'], [68, '#8a6414'], [65, '#efd9a0']] as const) { c.beginPath(); c.arc(cx, cy, r, 0, Math.PI * 2); c.fillStyle = fill; c.fill(); }
    if (m.icon) c.drawImage(m.icon, cx - 46, cy - 46, 92, 92);
    else text('?', cx, cy + 24, `70px ${DISPLAY}`, INK);
    m.lines.forEach((line, n) => text(line, cx, cy + 128 + n * 44, NAME, INK));
  });
  c.fillStyle = INK; c.fillRect(60, H - 128, W - 120, 4);
  text(APP_NAME, 84, H - 66, `44px ${DISPLAY}`, INK, 'left');
  text(site, W - 84, H - 68, `38px ${TEXT}`, SOFT, 'right');
  return new Promise((ok, no) => canvas.toBlob((b) => (b ? ok({ blob: b, preview: canvas.toDataURL('image/png') }) : no(new Error('no picture'))), 'image/png'));
}
