// WCAG AA contrast check of every theme token pair, in every skin and in light and dark.
// Usage: node e2e/contrast.mjs   (exit 1 when a pair fails)
// Resolves the real CSS (var() chains included) in Chromium, so it checks what users see.
import { readFileSync } from 'node:fs';
import { chromium } from 'playwright';

const css = ['themes', 'boards'].map((f) => readFileSync(new URL(`../frontend/src/lib/themes/${f}.css`, import.meta.url), 'utf8').replace(/^@import .*$/gm, '')).join('\n');
const SKINS = ['tradicional', 'casina', 'burbuja', 'rua'];
const MODES = ['light', 'dark', 'boyberry']; // the last one: the colours of that board on top of the theme, always dark
// [foreground, background, minimum ratio, what it is]
const TEXT = 4.5, UI = 3;
const PAIRS = [
  ['--text', '--bg', TEXT, 'body text'],
  ['--text', '--surface', TEXT, 'text on cards'],
  ['--text', '--surface-2', TEXT, 'text on inputs and secondary buttons'],
  ['--muted', '--bg', TEXT, 'secondary text'],
  ['--muted', '--surface', TEXT, 'secondary text on cards'],
  ['--muted', '--surface-2', TEXT, 'secondary text on inputs'],
  ['--accent-ink', '--accent', TEXT, 'primary buttons'],
  ['--accent-2-ink', '--accent-2', TEXT, 'blue buttons and info badges'],
  ['--bad-ink', '--bad', TEXT, 'danger buttons'],
  ['--warn-ink', '--warn', TEXT, 'warning badges'],
  ['--link', '--bg', TEXT, 'links'],
  ['--link', '--surface', TEXT, 'links on cards'],
  ['--on-soft', '--bad-soft', TEXT, 'error messages'],
  ['--on-soft', '--good-soft', TEXT, 'notices'],
  ['--text', '--sq-bg', TEXT, 'square names on the board', '.paper'],
  ['--muted', '--sq-bg', TEXT, 'prices on the board', '.paper'],
  ['--text', '--center-solid', TEXT, 'board centre text', '.paper'],
  ['--good', '--sq-bg', UI, 'houses on the board', '.paper'],
  ['--text', '--surface', TEXT, 'title deed text', '.paper'],
  ['--deck-a-ink', '--deck-a', UI, 'first deck (large text)'],
  ['--deck-b-ink', '--deck-b', UI, 'second deck (large text)'],
  ['--bad-ink', '--bad', TEXT, 'error toasts and counters'],
  ['--good-ink', '--good', TEXT, 'success toasts'],
  ['--control-accent', '--surface', UI, 'checkboxes and sliders'],
  ['--control', '--surface', UI, 'input and checkbox borders on cards'],
  ['--control', '--bg', UI, 'input borders on the page'],
  ['--focus', '--bg', UI, 'focus ring'],
  ['--focus', '--surface', UI, 'focus ring on cards'],
  ['--good', '--surface', UI, 'money gained'],
  ['--bad', '--surface', UI, 'money lost / errors border'],
  // quiet buttons (#97): the outline in --control, and red words for what leaves or deletes
  ['--control', '--surface-2', UI, 'quiet button outline in the chat'],
  ['--bad', '--bg', TEXT, 'red quiet buttons on the page'],
  ['--bad', '--surface', TEXT, 'red quiet buttons on cards'],
  ['--bad', '--surface-2', TEXT, 'red quiet buttons in the chat'],
  // what the review of the themes found nobody was looking at (#215)
  ['--accent', '--sq-bg', TEXT, 'the rent that applies, in a title deed', '.paper'],
  ['--btn-edge-2', '--surface', UI, 'secondary button outline on cards'],
  ['--btn-edge-2', '--bg', UI, 'secondary button outline on the page'],
  ['--focus', '--sq-bg', UI, 'focus ring on a square', '.paper'],
  ['--btn-edge-2', '--sq-bg', UI, 'secondary button outline on a property card', '.paper'],
  ['--text', '--surface-2', TEXT, 'secondary button text on a property card', '.paper'],
  ['--icon', '--surface', UI, 'icons'],
  ['--icon-2', '--surface', UI, 'icon accents'],
  ['--icon', '--sq-bg', UI, 'icons on the board', '.paper'],
  ['--icon-2', '--sq-bg', UI, 'icon accents on the board', '.paper'],
];

const browser = await chromium.launch();
const page = await browser.newPage();
await page.setContent(`<!doctype html><html><head><style>${css}</style></head><body><div class="paper" id="paper"></div></body></html>`);
let failures = 0;
// high contrast (#79): text, secondary text and links on every background reach AAA (7:1)
const AAA = 7;
const STRONG = new Set(['--text', '--muted', '--link']);
for (const contrast of ['normal', 'more']) {
for (const skin of SKINS) {
  for (const mode of MODES) {
    const pairs = contrast === 'more' ? PAIRS.map((p) => (STRONG.has(p[0]) && p[2] === TEXT ? [p[0], p[1], AAA, `${p[3]} (high contrast)`, p[4]] : p)) : PAIRS;
    const rows = await page.evaluate(({ skin, mode, contrast, pairs }) => {
      const root = document.documentElement;
      root.dataset.skin = skin;
      root.dataset.mode = mode === 'boyberry' ? 'dark' : mode;
      if (mode === 'boyberry') root.dataset.look = mode;
      else delete root.dataset.look;
      root.dataset.contrast = contrast;
      const plain = document.createElement('div');
      document.body.append(plain);
      const onPaper = document.createElement('div');
      document.getElementById('paper').append(onPaper);
      let probe = plain;
      const resolve = (token) => {
        probe.style.color = `var(${token})`;
        const c = getComputedStyle(probe).color; // "rgb(r, g, b)" or "rgba(…)" / color(srgb …)
        const n = c.match(/[\d.]+/g).map(Number);
        return c.startsWith('color(') ? n.slice(0, 3).map((v) => v * 255) : n.slice(0, 3);
      };
      const lum = ([r, g, b]) => {
        const f = (v) => ((v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
        return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
      };
      return pairs.map(([fg, bg, min, what, context]) => {
        probe = context ? onPaper : plain;
        const [a, b] = [lum(resolve(fg)), lum(resolve(bg))];
        const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
        return { fg, bg, min, what, ratio: Math.round(ratio * 100) / 100 };
      });
    }, { skin, mode, contrast, pairs });
    for (const r of rows) {
      if (r.ratio < r.min) {
        failures++;
        console.log(`FAIL ${skin}/${mode}${contrast === 'more' ? '/high-contrast' : ''}: ${r.what} (${r.fg} on ${r.bg}) ${r.ratio}:1 < ${r.min}:1`);
      }
    }
  }
}
}
await browser.close();
console.log(failures ? `${failures} pairs below the minimum` : 'All theme colour pairs meet WCAG AA (and AAA for text in high contrast)');
process.exit(failures ? 1 : 0);
