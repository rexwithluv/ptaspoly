// Rebuild the static app icons from the brand mark (frontend/src/lib/brand-mark.ts), in the
// colours of the default theme (Tradicional). Run from the repo root after changing the mark:
//   node e2e/make-icons.mjs
import { writeFileSync } from 'node:fs';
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
await browser.close();
