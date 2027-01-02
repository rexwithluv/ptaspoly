/* node graba.mjs <carpeta> [pieza...]: graba cada música del BoyBerry (dos vueltas) y mide su volumen (LUFS; «móvil»: solo lo que pasa de 400 Hz, que es lo que da su altavoz), el pico y el salto al volver a empezar.
   Al final, un mp3 con las cinco nuevas seguidas (15 s cada una). */
import { execSync } from 'node:child_process'; import { mkdirSync, writeFileSync } from 'node:fs'; import { createRequire } from 'node:module';
const FRONT = new URL('../../../../frontend/', import.meta.url).pathname, { chromium } = createRequire(import.meta.url)('playwright'), esb = createRequire(FRONT + 'package.json')('esbuild');
const [OUT, ...ids] = process.argv.slice(2), NEW = ['bb_jail', 'bb_night', 'bb_pray', 'bb_auction', 'bb_end'], all = ids.length ? ids : ['boyberry', ...NEW]; mkdirSync(OUT, { recursive: true });
const js = esb.buildSync({ entryPoints: [FRONT + 'src/lib/music-engine.ts'], bundle: true, format: 'iife', globalName: 'M', write: false }).outputFiles[0].text, b = await chromium.launch();
const sh = (c) => execSync(c, { encoding: 'utf8' });
await Promise.all(all.map(async (id) => {
  const p = await b.newPage(); await p.addScriptTag({ content: js });
  const r = await p.evaluate(async (id) => {
    const loop = (60 / M.STYLES[id].bpm / 2) * 64, D = Math.ceil(loop * 2 + 2), c = new OfflineAudioContext(2, 44100 * D, 44100); Object.defineProperty(c, 'state', { get: () => 'running' });
    const e = new M.MusicEngine(c, 0.8, { setInterval: () => 1, clearInterval() {} }); for (let t = 0.1; t < D; t += 0.1) c.suspend(t).then(() => { e.tick(); c.resume(); });
    e.play(id); const x = await c.startRendering(), L = x.getChannelData(0), R = x.getChannelData(1), o = new Float32Array(L.length * 2); for (let i = 0; i < L.length; i++) { o[2 * i] = L[i]; o[2 * i + 1] = R[i]; }
    const step = (a, z) => { let m = 0; for (let i = a; i < z; i++) m = Math.max(m, Math.abs(L[i] - L[i - 1])); return m; }, at = Math.round((0.1 + loop) * 44100), bar = Math.round(loop / 8 * 44100);
    let s = ''; const u = new Uint8Array(o.buffer); for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768));
    return { pcm: btoa(s), loop, seam: step(at - 2000, at + 2000), usual: step(at - bar - 2000, at - bar + 2000) };
  }, id);
  writeFileSync(`${OUT}/${id}.f32`, Buffer.from(r.pcm, 'base64')); const I = `-f f32le -ar 44100 -ac 2 -i ${OUT}/${id}.f32`;
  console.log(id.padEnd(11), `vuelta ${r.loop.toFixed(1)} s · salto al volver ${r.seam.toFixed(3)} (en un compás cualquiera ${r.usual.toFixed(3)}) ·`, sh(`ffmpeg -hide_banner ${I} -af ebur128=peak=true -f null - 2>&1 | grep -E "^ +(I|Peak):"`).replace(/\s+/g, ' '),
    '· móvil', sh(`ffmpeg -hide_banner ${I} -af highpass=f=400,highpass=f=400,ebur128 -f null - 2>&1 | grep -E "^ +I:" | tail -1`).trim());
}));
await b.close();
if (!ids.length) {
  const D = 15, parts = NEW.map((id) => `-f f32le -ar 44100 -ac 2 -ss 1.6 -t ${D} -i ${OUT}/${id}.f32`).join(' ');
  sh(`ffmpeg -y -loglevel error ${parts} -filter_complex "${NEW.map((_, i) => `[${i}]afade=t=in:d=0.4,afade=t=out:st=${D - 1.2}:d=1.2,apad=pad_dur=0.6[a${i}]`).join(';')};${NEW.map((_, i) => `[a${i}]`).join('')}concat=n=${NEW.length}:v=0:a=1,volume=6dB,alimiter=limit=0.9" -b:a 160k ${OUT}/boyberry-cinco-musicas.mp3`);
}
