import { chromium, writeFileSync, readFileSync } from './base.mjs'; import { execSync } from 'node:child_process'; import { createRequire } from 'node:module';
const esb = createRequire('../../../frontend/package.json')('esbuild'), OUT = './salida/';
const js = esb.buildSync({ entryPoints: ['../wt-boy/frontend/src/lib/music-engine.ts'], bundle: true, format: 'iife', globalName: 'M', write: false }).outputFiles[0].text;
const b = await chromium.launch();
await Promise.all((process.argv.slice(2).length ? process.argv.slice(2) : ['perreo', 'funk', 'after', 'tui']).map(async (id) => { const p = await b.newPage(); await p.addScriptTag({ content: js });
  const r = await p.evaluate(async (id) => { const D = 34, c = new OfflineAudioContext(2, 44100 * D, 44100); Object.defineProperty(c, 'state', { get: () => 'running' });
    const e = new M.MusicEngine(c, 0.8, { setInterval: () => 1, clearInterval() {} }); for (let t = 0.1; t < D; t += 0.1) c.suspend(t).then(() => { if (t > 31.5) e.fadeAll(); e.tick(); c.resume(); });
    e.play(id); const r = await c.startRendering(), L = r.getChannelData(0), R = r.getChannelData(1), o = new Float32Array(L.length * 2); for (let i = 0; i < L.length; i++) { o[2 * i] = L[i]; o[2 * i + 1] = R[i]; }
    let s = ''; const u = new Uint8Array(o.buffer); for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768)); return btoa(s); }, id);
  const f = `../${id}.f32`; writeFileSync(f, Buffer.from(r, 'base64')); const I = `-f f32le -ar 44100 -ac 2 -i ${f}`;
  console.log(id, execSync(`ffmpeg -hide_banner ${I} -af ebur128=peak=true -f null - 2>&1 | grep -E "^ +(I|Peak|LRA):"`, { encoding: 'utf8' }).replace(/\s+/g, ' '));
  if (id === 'boyberry') { execSync(`ffmpeg -y -loglevel error ${I} -af loudnorm=I=-15:TP=-1.5 -ar 44100 -b:a 160k ${OUT}boyberry-final.mp3`); execSync(`ffmpeg -y -loglevel error ${I} -t 12 -lavfi showspectrumpic=s=900x260:scale=log:fscale=log:stop=12000:legend=0 ../bb-shots/sp-${id}.png`); } }));
await b.close();
