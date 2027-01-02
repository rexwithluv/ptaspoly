// «Vitrina de otra persona»: fotos del perfil de una amistad con 31 logros, como quedó en la app.
// node design/v3/fuentes/vitrina/hecho.mjs <fichero.png>   con el entorno local en marcha (BASE_URL)
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)('playwright');
const out = process.argv[2];
const BASE = process.env.BASE_URL ?? 'http://localhost:5198';
const A = (s) => s.split(' ').map((x) => { const [key, level = 1] = x.split(':'); return key[0] === '?' ? { key: null, secret: true, level: +level } : { key, secret: false, level: +level, of: OF[key] ?? 1, mine: mine.has(key) }; });
const OF = { late_nights: 3, table_hours: 3, on_time: 2, houses: 3, rents: 3, trades: 3, taxi: 2, winner: 3, ruined: 3, inseparable: 2 };
const mine = new Set('night_owl first_deed whole_street houses church rents trades streetlights taxi prayer winner full_table'.split(' '));
const all = A('night_owl late_nights:2 table_hours:2 at_once on_time first_deed whole_street houses:2 church transports utilities rents:2 madrid_rent close_win trades:2 gift penniless streetlights taxi tip prayer unanswered winner:2 thrashing ruined silver full_table inseparable globetrotter ?1 ?2');
const person = { id: 'x', name: 'Uxía', piece: 'heel', color: '#7b3f9e', username: 'uxia.das.rias', pronouns: 'ella', address: 'f', motto: 'Se non chove, farolas', cover: 'ria', frame: null, title: 'believer', since: '2026-11-08' };
const loc = (es) => ({ es, gl: es });
const profile = { person: { ...person, piece: 'queimada' }, mine: false, friendship_id: 1, hidden: [], almost: null,
  numbers: { games: { played: 23, active: 2, finished: 21, won: 11 }, rent: { total: 61240, week: 900 }, best_square: { name: loc('Praza do Obradoiro'), amount: 9400 }, top_rent: 1400, bankruptcies: 4, on_time_streak: 57 },
  recent: [['Venres de furancho', 'won', 1], ['Revancha do USC', 'played', 2], ['Noite de farolas', 'bankrupt', 4]].map(([name, result, place], i) => ({ id: null, name, board: loc('Galicia'), finished_at: `2026-12-${20 - i * 5}`, players: 4, result, place })),
  medals: { count: 31, total: 93, showcase: [all[8], all[1], all[29]], all },
  versus: { games: 9, finished: 8, you: { won: 3, rent: 18200, auctions: 9, ruined: 1 }, them: { won: 5, rent: 24100, auctions: 7, ruined: 2 } } };
const me = { id: 1, email: 'a@example.com', email_verified: true, verify_by: null, must_verify: false, display_name: 'Ana', piece: 'octopus', avatar_color: '#0072b2', locale: 'es', is_admin: false, legal_pending: [], news: [], friend_requests: 0, to_claim: 0,
  feedback_replies: 0, push_available: false, email_available: true, ui_prefs: { theme: 'tradicional', dark: 'light', festive: false, motion: 'off' }, timezone: 'Europe/Madrid', quiet_start: null, quiet_end: null, away_until: null, address: 'f', pronouns: 'ella', motto: null, cover: 'vila',
  profile_hidden: [], frame: null, title: null, username: 'ana', username_suggestion: null, two_factor: false, two_factor_available: false, two_factor_required: false };
const FAMILIES = { clock: 'night_owl late_nights table_hours at_once on_time', bricks: 'first_deed whole_street houses church transports utilities', money: 'rents madrid_rent close_win trades gift penniless', night: 'streetlights taxi tip prayer unanswered', winning: 'winner thrashing ruined silver', people: 'full_table inseparable', boards: 'globetrotter' };
const familyOf = Object.fromEntries(Object.entries(FAMILIES).flatMap(([id, keys]) => keys.split(' ').map((k) => [k, id])));
for (const a of all) { a.family = familyOf[a.key] ?? 'secret'; if (!a.key) a.of = null; }
const GOALS = { trades: [1, 10, 50] };
const list = { total: 93, got: 12, reading: false, wear: {}, families: Object.entries(FAMILIES).map(([id, keys]) => ({ id, items: keys.split(' ').map((key) => ({ key, secret: false, goals: GOALS[key] ?? [1], level: mine.has(key) ? 1 : 0, value: 4, less: false, claim: [], prizes: [], at: null, detail: null })) })) };
const b = await chromium.launch();
const ctx = await b.newContext({ viewport: { width: 390, height: 800 }, deviceScaleFactor: 2, locale: 'es-ES', reducedMotion: 'reduce' });
const p = await ctx.newPage();
await p.route((u) => u.pathname.startsWith('/api/'), (r) => {
  const u = new URL(r.request().url()).pathname;
  return r.fulfill({ json: u.endsWith('/me') ? me : u.endsWith('/profile') ? profile : u.endsWith('/achievements') ? list : u.includes('games') ? [] : {} });
});
const shots = [];
const shot = async () => { await p.evaluate(() => { document.activeElement?.blur(); }); await p.waitForTimeout(400); shots.push((await p.screenshot()).toString('base64')); };
await p.goto(`${BASE}/friends/x`); await p.locator('#h-showcase').waitFor(); await p.evaluate(() => document.fonts.ready.then(() => 0));
await p.evaluate(() => scrollTo(0, document.querySelector('#h-showcase').getBoundingClientRect().top + scrollY - 190)); await shot();
await p.getByRole('button', { name: 'Ver sus logros' }).click(); await shot();
await p.getByRole('button', { name: /^Trato hecho/ }).click(); await p.getByText('Tú también lo tienes').waitFor(); await shot();
const sheet = await b.newPage({ viewport: { width: 1500, height: 900 } });
await sheet.setContent(`<style>body{margin:0;padding:28px 32px 32px;font-family:Georgia,'DejaVu Serif',serif;color:#1f1a14;background:#fff;display:grid;grid-template-columns:repeat(3,1fr);gap:28px}b{display:block;font-size:24px;margin-bottom:10px}img{width:100%;box-sizing:border-box;border:2px solid #1f1a14;border-radius:8px}</style>
  ${['La vitrina', 'Todos sus logros', 'Al tocar uno'].map((t, i) => `<div><b>${t}</b><img src="data:image/png;base64,${shots[i]}"></div>`).join('')}`);
await sheet.screenshot({ path: out, fullPage: true });
await b.close();
