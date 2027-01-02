// «Vitrina»: la balda tapaba el pie de los premios. Cuatro formas de arreglarlo, sobre tu perfil de verdad (solo cambia el CSS).
// node design/v3/fuentes/vitrina/balda.mjs <carpeta>   con el frontend de la v3.4.0 en marcha (BASE_URL), que es la que tenía balda; la API va simulada
import { createRequire } from 'node:module';
const { chromium } = createRequire(new URL('../../../../e2e/package.json', import.meta.url))('playwright');
const out = process.argv[2];
const BASE = process.env.BASE_URL ?? 'http://localhost:5198';
const loc = (es) => ({ es, gl: es });
const M = (key, level, of) => ({ key, secret: false, level, of, family: 'clock' });
const showcase = [M('church', 1, 1), M('late_nights', 2, 3), M('night_owl', 1, 1)];
const me = { id: 1, email: 'a@example.com', email_verified: true, verify_by: null, must_verify: false, display_name: 'Ana', piece: 'octopus', avatar_color: '#0072b2', locale: 'es', is_admin: false, legal_pending: [], news: [], friend_requests: 0, to_claim: 0,
  feedback_replies: 0, push_available: false, email_available: true, ui_prefs: { theme: 'tradicional', dark: 'light', festive: false, motion: 'off' }, timezone: 'Europe/Madrid', quiet_start: null, quiet_end: null, away_until: null, address: 'f', pronouns: 'ella', motto: null, cover: 'vila',
  profile_hidden: [], frame: null, title: null, username: 'ana', username_suggestion: null, two_factor: false, two_factor_available: false, two_factor_required: false };
const profile = { person: { id: 1, name: 'Ana', piece: 'octopus', color: '#0072b2', username: 'ana', pronouns: 'ella', address: 'f', motto: null, cover: 'vila', frame: null, title: null, since: '2026-11-08' }, mine: true, friendship_id: null, hidden: [], versus: null,
  almost: [{ key: 'houses', value: 41, goal: 50 }, { key: 'trades', value: 7, goal: 10 }], medals: { count: 12, total: 93, showcase, all: showcase },
  numbers: { games: { played: 23, active: 2, finished: 21, won: 11 }, rent: { total: 61240, week: 900 }, best_square: { name: loc('Praza do Obradoiro'), amount: 9400 }, top_rent: 1400, bankruptcies: 4, on_time_streak: 57 }, recent: [] };
const item = (key, goals, level, value) => ({ key, secret: false, goals, level, value, less: false, claim: [], prizes: [], at: null, detail: null });
const list = { total: 93, got: 12, reading: false, wear: {}, families: [{ id: 'bricks', items: [item('houses', [10, 50, 150], 1, 41), item('trades', [1, 10, 50], 1, 7)] }] };
// la medalla mide 78 px; `ul::after` es la balda
const IDEAS = {
  hoy: ['Ahora', 'La balda tapa el pie.', ''],
  a: ['A. Posadas', 'La balda baja y los premios se apoyan encima, enteros.', 'U::after { top: 77px !important } U strong { margin-top: 14px !important }'],
  b: ['B. Con peana', 'Cada premio, en su pie de madera sobre la balda.', `U::after { top: 92px !important } U strong { margin-top: 30px !important }
    U button::before { content: ''; position: absolute; top: 72px; left: 50%; translate: -50% 0; width: 46px; height: 22px; background: var(--text); clip-path: polygon(16% 0, 84% 0, 100% 100%, 0 100%) }
    U button::after { content: ''; position: absolute; top: 74px; left: 50%; translate: -50% 0; width: 42px; height: 18px; background: var(--accent); clip-path: polygon(16% 0, 84% 0, 100% 100%, 0 100%) }
    U .medal { z-index: 1 }`],
  c: ['C. Por delante', 'La balda queda detrás y los premios, enteros, delante.', 'U::after { top: 60px !important; z-index: 0 } U button { z-index: 1 } U strong { margin-top: 4px !important }'],
  d: ['D. Colgadas', 'La balda pasa a ser una barra, y cuelgan de una cinta.', `U::after { top: 0 !important } U button { padding-top: 34px !important } U strong { margin-top: 2px !important }
    U button::before { content: ''; position: absolute; top: 9px; left: 50%; translate: -50% 0; width: 26px; height: 30px; box-sizing: border-box; border: solid var(--text); border-width: 0 2px; background: linear-gradient(90deg, var(--accent) 34%, var(--surface) 34% 66%, var(--accent) 66%) }
    U .medal { z-index: 1 }`]
};
const b = await chromium.launch({ executablePath: process.env.CHROME || undefined });
const ctx = await b.newContext({ viewport: { width: 390, height: 900 }, deviceScaleFactor: 2, locale: 'es-ES', reducedMotion: 'reduce' });
const p = await ctx.newPage();
p.on('pageerror', (e) => console.log('ERROR', e.message));
await p.route((u) => u.pathname.startsWith('/api/'), (r) => {
  const u = new URL(r.request().url()).pathname;
  return r.fulfill({ json: u.endsWith('/me') ? me : u.endsWith('/profile') ? profile : u.endsWith('/achievements') ? list : u.includes('games') ? [] : {} });
});
const shots = {};
for (const dark of ['light', 'dark']) {
  me.ui_prefs.dark = dark;
  for (const [id, [, , css]] of Object.entries(IDEAS)) {
    await p.goto(`${BASE}/profile`); await p.locator('#h-showcase').waitFor();
    if (css) await p.addStyleTag({ content: css.replaceAll('U', 'section[aria-labelledby="h-showcase"] > ul') });
    await p.evaluate(() => document.fonts.ready.then(() => 0)); await p.waitForTimeout(300);
    shots[id + dark] = (await p.locator('section[aria-labelledby="h-showcase"]').screenshot()).toString('base64');
  }
}
me.ui_prefs.dark = 'light';
await p.goto(`${BASE}/profile`);
await p.getByRole('button', { name: /^Fiebre del ladrillo/ }).click();
await p.getByRole('dialog', { name: 'Fiebre del ladrillo' }).waitFor(); await p.waitForTimeout(300);
await p.screenshot({ path: `${out}/te-falta-poco.png` });
const s = await b.newPage({ viewport: { width: 1500, height: 300 } });
await s.setContent(`<style>body{margin:0;padding:28px;font-family:Georgia,'DejaVu Serif',serif;color:#1f1a14;background:#fff;display:grid;grid-template-columns:repeat(5,1fr);gap:22px}b{font-size:22px}p{margin:4px 0 12px;min-height:3.9em;line-height:1.3}img{display:block;width:100%;margin-bottom:14px}</style>
  ${Object.entries(IDEAS).map(([id, [n, d]]) => `<div><b>${n}</b><p>${d}</p><img src="data:image/png;base64,${shots[id + 'light']}"><img src="data:image/png;base64,${shots[id + 'dark']}"></div>`).join('')}`);
await s.screenshot({ path: `${out}/vitrina-balda-1.png`, fullPage: true });
await b.close();
