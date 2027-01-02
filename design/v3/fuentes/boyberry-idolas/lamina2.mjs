// La segunda lámina de dibujos, con las fotos de fotos2.mjs: node lamina2.mjs <carpeta>
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
const { chromium } = createRequire(import.meta.url)('playwright');
const dir = process.argv[2];
const img = (n) => `<img src="data:image/png;base64,${readFileSync(`${dir}/${n}.png`).toString('base64')}">`;
const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1480, height: 600 } });
await p.setContent(`<style>body{margin:0;padding:26px 32px 30px;background:#0e1236;color:#fffaf0;font-family:Georgia,'DejaVu Serif',serif}h1{margin:6px 8px 12px;font-size:32px}img{width:100%;display:block;margin-bottom:22px}</style><h1>Bad Gyal</h1>${img('bg')}<h1>La coleta de Ariana Grande</h1>${img('ar')}`);
await p.screenshot({ path: `${dir}/boyberry-idolas-3-segunda-ronda.png`, fullPage: true });
await b.close();
