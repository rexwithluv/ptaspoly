import { chromium, B, readFileSync, writeFileSync } from './base.mjs';
const O = '../bb-shots/', S = JSON.parse(readFileSync(O + 'set.json')), only = process.argv.slice(2);
const G = (s) => s.split(' ').map((c, i) => `--g${i + 1}:${c}`).join(';');
const R = ":root[data-skin][data-board='boyberry'],:root[data-skin] [data-board='boyberry']", Q = ":root[data-skin][data-mode] [data-board='boyberry'] .paper.board, :root[data-skin][data-mode] [data-board='boyberry'].mini";
export const PAL = {
  A: { css: `${R}{${G('#c0ed21 #ffcf78 #b0370f #fd0274 #03b4d9 #1230f5 #851cab #141a46')}} ${Q}{--sq-bg:#fffaf0;--corner-bg:#ffd9e8;--board-line:#141a46;--board-frame:#141a46;--icon-2:#d4005f;--icon-fill:#e4f6a0;--text:#141a46;--icon:#141a46;--muted:#3a3f66;--good:#3f6b00;--bad:#c40056}` },
  B: { css: `${R}{${G('#ffe45c #ffab1a #ff7048 #fd0274 #b01598 #7b2ff7 #2946bd #141a46')}} ${Q}{--sq-bg:#fffaf0;--corner-bg:#141a46;--board-line:#141a46;--board-frame:#141a46;--icon-2:#d4005f;--icon-fill:#ffe45c;--text:#141a46;--icon:#141a46;--muted:#3a3f66;--good:#3f6b00;--bad:#c40056} [data-board='boyberry'] .sq.corner{--text:#fffaf0;--icon:#fffaf0;--icon-2:#c0ed21;--icon-fill:#fd0274;--good:#c0ed21;color:#fffaf0}` },
  C: { css: `${R}{${G('#c0ed21 #f29400 #d9481c #fd0274 #03b4d9 #2f74f0 #c58bff #fffaf0')}} ${Q}{--sq-bg:#1c2361;--corner-bg:#4a0d4f;--board-line:#070a24;--board-frame:#070a24;--icon-2:#c0ed21;--icon-fill:#fd0274;--text:#fffaf0;--icon:#fffaf0;--muted:#cdd2f2;--good:#c0ed21;--bad:#ff8fc2;--mortgage-stripes:repeating-linear-gradient(45deg,rgb(255 250 240 / .28) 0 2px,transparent 2px 6px)}` },
};
const X = `[data-board='boyberry'] .sq .owner{filter:drop-shadow(-1.5px 0 0 var(--text)) drop-shadow(0 1.5px 0 var(--text))} [data-board='boyberry'] .board.paper{background-color:var(--board-line)!important} [data-board='boyberry'] .note .chip{background:var(--sq-bg)}`;
const b = await chromium.launch();
await Promise.all(Object.entries(PAL).flatMap(([k, v]) => [['pc', 1440, 950], ['mob', 390, 844]].map(async ([d, w, h]) => {
  if (only.length && !only.includes(k)) return;
  const ctx = await b.newContext({ storageState: S.st[0], viewport: { width: w, height: h }, deviceScaleFactor: 2, locale: 'es-ES' }), p = await ctx.newPage();
  await p.goto(`${B}/games/${S.gid}`); await p.waitForSelector('.board'); await p.addStyleTag({ content: v.css + X }); await p.waitForTimeout(3000);
  if (d === 'pc') { await p.locator('.board-wrap').screenshot({ path: `${O}pal-${k}.png` }); await p.locator('.board-wrap').first().screenshot({ path: `${O}pal-${k}-lado.png` }).catch((e) => console.log('lado', e.message.slice(0, 80))); }
  await p.screenshot({ path: `${O}pal-${k}-${d}.png` });
}))); await b.close();
