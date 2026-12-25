import { chromium, api, readFileSync } from './base.mjs';
const O = '../pf-shots/', { st } = JSON.parse(readFileSync(O + 'home.json')), SC = Number(process.argv[2] ?? 1); const b = await chromium.launch();
const at = (h, d = '2026-12-24') => new Date(`${d}T${h}:00Z`);
async function shot(name, who, w, h, time, o = {}) {
  const ctx = await b.newContext({ storageState: st[who], viewport: { width: w, height: h }, deviceScaleFactor: SC, locale: 'es-ES', timezoneId: 'Europe/Madrid', reducedMotion: 'reduce' });
  const p = await ctx.newPage(); p.on('pageerror', (e) => console.log(name, String(e)));
  if (o.home) await ctx.route('**/api/me/home', async (r) => { const a = await r.fetch(), j = await a.json(); r.fulfill({ response: a, json: o.home(j) }); });
  if (time) await p.addInitScript(`{ const D = Date, t0 = D.now(), d = ${time.getTime()} - t0; Date = class extends D { constructor(...a) { a.length ? super(...a) : super(D.now() + d); } static now() { return D.now() + d; } }; }`);
  await p.goto('http://localhost:8080/'); await p.locator('.xornal').waitFor(); await p.waitForTimeout(600);
  await p.screenshot({ path: O + name + '.png', fullPage: !o.clip, ...(o.clip ? { clip: o.clip } : {}) }); await ctx.close();
}
const run = [['in-m', 'Ana', 390, 844], ['in-pc', 'Ana', 1280, 860], ['in-320', 'Ana', 320, 640]];
const top = { x: 0, y: 60, width: 390, height: 290 }, silent = (j) => ({ ...j, plaza: { ...j.plaza, people: j.plaza.people.map((p) => ({ ...p, waits: null, says: null })) } });
await Promise.all(run.map((r) => shot(...r)));
await Promise.all([shot('pz-dia', 'Ana', 390, 844, at('10:00'), { clip: top }), shot('pz-noche', 'Ana', 390, 844, at('22:30'), { clip: top, home: silent }), shot('pz-nadie', 'Ana', 390, 844, at('16:00'), { clip: top, home: (j) => ({ ...j, plaza: { people: [], more: 0 } }) })]);
// the first drizzly day from the 24th on
let k = 0; const hash = (t) => { let h = 0; for (const c of t) h = (h * 31 + c.charCodeAt(0)) >>> 0; return h; }; while (hash(`orballo-2026-11-${1 + k}`) % 6) k++;
await Promise.all([shot('pz-orballo', 'Ana', 390, 844, at('12:00', `2026-12-${String(1 + k).padStart(2, '0')}`), { clip: top }), shot('pz-tres', 'Ana', 390, 844, at('16:00'), { clip: top, home: (j) => ({ ...j, plaza: { people: j.plaza.people.slice(0, 3), more: 0 } }) }), shot('in-vacio', 'Dani', 390, 844, at('16:00'), { home: (j) => ({ started: false, plaza: { people: [], more: 0 }, news: [] }) })]);
await b.close();
