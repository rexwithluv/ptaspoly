// Rebuild the static app icons from the brand mark (frontend/src/lib/brand-mark.ts), in the
// colours of the default theme (Tradicional). Run from the repo root after changing the mark:
//   node e2e/make-icons.mjs
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { chromium } from 'playwright';
import { coinMark, svgDoc } from '../frontend/src/lib/brand-mark.ts';

const BG = '#8c1c2c', INK = '#f6eedb';
const OUT = new URL('../frontend/static/icons/', import.meta.url);
writeFileSync(new URL('icon.svg', OUT), svgDoc(coinMark(BG, INK)) + '\n');

const browser = await chromium.launch();
const page = await browser.newPage();
const shots = [
  // [file, size, svg] - maskable and apple-touch fill the whole square (the OS rounds or masks it)
  ['icon-192.png', 192, svgDoc(coinMark(BG, INK), 192)],
  ['icon-512.png', 512, svgDoc(coinMark(BG, INK), 512)],
  ['apple-touch-icon.png', 180, svgDoc(coinMark(BG, INK, { radius: 0 }), 180)],
  // maskable: keep the coin inside the central 80 % safe zone
  ['icon-512-maskable.png', 512, `<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 100 100"><rect width="100" height="100" fill="${BG}"/><g transform="translate(12 12) scale(.76)">${coinMark(BG, INK, { radius: 0 })}</g></svg>`],
];
for (const [file, size, svg] of shots) {
  await page.setViewportSize({ width: size, height: size });
  await page.setContent(`<html><body style="margin:0;background:transparent">${svg}</body></html>`);
  await page.locator('svg').screenshot({ path: new URL(file, OUT).pathname, omitBackground: true });
  console.log('✓', file);
}

// favicon.ico, for whatever does not take the SVG (old browsers, search engines): an .ico holding a PNG
await page.setViewportSize({ width: 32, height: 32 });
await page.setContent(`<html><body style="margin:0;background:transparent">${svgDoc(coinMark(BG, INK), 32)}</body></html>`);
const small = await page.locator('svg').screenshot({ omitBackground: true });
const head = Buffer.alloc(22);
[[2, 1], [4, 1], [10, 1], [12, 32]].forEach(([at, n]) => head.writeUInt16LE(n, at));
head.writeUInt8(32, 6); head.writeUInt8(32, 7);
head.writeUInt32LE(small.length, 14); head.writeUInt32LE(22, 18);
writeFileSync(new URL('../favicon.ico', OUT), Buffer.concat([head, small]));
console.log('✓ favicon.ico');

// shortcuts in the app's icon menu (manifest): «Mis partidas» (the dice) and «Nueva partida» (a plus)
const sprite = readFileSync(new URL('../frontend/src/lib/icons/IconSprite.svelte', import.meta.url), 'utf8');
const symbol = (id) => sprite.match(new RegExp(`<symbol id="i-${id}" viewBox="0 0 24 24">([\\s\\S]*?)</symbol>`))[1];
const glyph = (inner) => `<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 24 24" style="--icon:${INK};--icon-2:${INK};--icon-fill:${BG};--icon-sw:1.8;color:${INK}"><rect width="24" height="24" rx="5" fill="${BG}"/><g transform="translate(4 4) scale(.6667)">${inner}</g></svg>`;
for (const [file, inner] of [
  ['shortcut-games.png', symbol('dice')],
  ['shortcut-new.png', `<path d="M12 4v16M4 12h16" stroke="${INK}" stroke-width="2.6" stroke-linecap="round" fill="none"/>`]
]) {
  await page.setViewportSize({ width: 96, height: 96 });
  await page.setContent(`<html><body style="margin:0;background:transparent">${glyph(inner)}</body></html>`);
  await page.locator('svg').screenshot({ path: new URL(file, OUT).pathname, omitBackground: true });
  console.log('✓', file);
}

// iPhone and iPad launch screens (apple-touch-startup-image): the page colour of the default
// theme with the coin and the name, so opening the installed app never flashes white.
// [css width, css height, pixel ratio]; frontend/src/app.html links each one with its media query.
const SPLASH = [
  [440, 956, 3], [430, 932, 3], [402, 874, 3], [393, 852, 3], [390, 844, 3], [375, 812, 3],
  [414, 896, 3], [414, 896, 2], [375, 667, 2], [320, 568, 2],
  [744, 1133, 2], [768, 1024, 2], [820, 1180, 2], [834, 1194, 2], [1024, 1366, 2]
];
const PAGE = '#cdb98f', TEXT = '#1f1a14';
const abril = readFileSync(new URL('../frontend/node_modules/@fontsource/abril-fatface/files/abril-fatface-latin-400-normal.woff2', import.meta.url)).toString('base64');
mkdirSync(new URL('splash/', OUT), { recursive: true });
const links = [];
for (const [w, h, dpr] of SPLASH) {
  const file = `splash/splash-${w * dpr}x${h * dpr}.png`;
  const splash = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: dpr });
  await splash.setContent(`<html><head><style>@font-face{font-family:Abril;src:url(data:font/woff2;base64,${abril})}
    body{margin:0;height:100vh;background:${PAGE};display:grid;place-items:center;align-content:center;gap:18px;font:400 ${Math.round(Math.min(w, 600) * 0.1)}px Abril;color:${TEXT}}
    svg{width:${Math.round(Math.min(w, 600) * 0.32)}px;height:auto}</style></head>
    <body>${svgDoc(coinMark(BG, INK))}<div>PtasPoly</div></body></html>`);
  await splash.evaluate(() => document.fonts.ready);
  await splash.screenshot({ path: new URL(file, OUT).pathname });
  await splash.close();
  links.push(`    <link rel="apple-touch-startup-image" media="(device-width: ${w}px) and (device-height: ${h}px) and (-webkit-device-pixel-ratio: ${dpr}) and (orientation: portrait)" href="%sveltekit.assets%/icons/${file}" />`);
  console.log('✓', file);
}
// keep app.html in step with the images
const APP = new URL('../frontend/src/app.html', import.meta.url);
const html = readFileSync(APP, 'utf8').replace(/\n {4}<!-- launch screens[\s\S]*?<!-- \/launch screens -->/, '');
writeFileSync(APP, html.replace('    <title>', `    <!-- launch screens on iPhone and iPad (generated by e2e/make-icons.mjs) -->\n${links.join('\n')}\n    <!-- /launch screens -->\n    <title>`));
console.log('✓ app.html');

await browser.close();
