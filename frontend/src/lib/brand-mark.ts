/*
 * The PtasPoly marks (#25): the drawn coin (the logo, everywhere) and the tilted stamp (the
 * "house seal": board centre and O Xornal). One geometry, used three ways:
 *  - as SVG symbols in IconSprite (colours from the theme's CSS variables),
 *  - as the favicon, rebuilt with the theme's colours when the theme changes,
 *  - as the app icons (static PNGs, Tradicional colours; see e2e/make-icons.mjs).
 * The P is a path, not text, so it never depends on a font being loaded.
 */

/** a bold, bracketed-serif P inside the coin (viewBox 0 0 100 100) */
export const P_PATH =
  'M37 33H54C62.5 33 67.5 37.6 67.5 44.6C67.5 51.6 62.5 56.2 54 56.2H48.5V63H52.5V67H37V63H41V37H37Z' +
  'M48.5 37V52.2H53.2C57.6 52.2 59.8 49.3 59.8 44.6C59.8 39.9 57.6 37 53.2 37Z';

/** the drawn coin: milled edge, inner ring and the P, all in `ink` over a rounded `bg` tile */
export function coinMark(bg: string, ink: string, opts: { radius?: number } = {}): string {
  const rx = opts.radius ?? 22;
  return (
    `<rect width="100" height="100" rx="${rx}" fill="${bg}"/>` +
    `<circle cx="50" cy="50" r="36" fill="none" stroke="${ink}" stroke-width="5" pathLength="240" stroke-dasharray="1.7 2.3"/>` +
    `<circle cx="50" cy="50" r="28.5" fill="none" stroke="${ink}" stroke-width="2.2"/>` +
    `<path d="${P_PATH}" fill="${ink}" fill-rule="evenodd"/>`
  );
}

/** the tilted stamp with a little house, in `color` on a `paper` stamp over a `bg` tile */
export function sealMark(bg: string, color: string, paper = '#fffdf7'): string {
  return (
    `<rect width="100" height="100" rx="22" fill="${bg}"/><g transform="rotate(-7 50 50)">` +
    `<rect x="18" y="18" width="64" height="64" fill="${paper}"/>` +
    `<rect x="18" y="18" width="64" height="64" fill="none" stroke="${bg}" stroke-width="5" stroke-dasharray="0.1 5.2" stroke-linecap="round"/>` +
    `<rect x="25" y="25" width="50" height="50" fill="none" stroke="${color}" stroke-width="2"/>` +
    `<path d="M31 55 50 37l19 18v18H31z" fill="${color}"/><rect x="46" y="60" width="8" height="13" fill="${paper}"/></g>`
  );
}

export const svgDoc = (inner: string, size = 100) =>
  `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 100 100">${inner}</svg>`;
