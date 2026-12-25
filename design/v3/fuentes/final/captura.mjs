// node captura.mjs <base local> <salida sin extensión>: el final de una partida de cinco, con datos de ejemplo.
// Hace falta el stack con PTASPOLY_TEST_MODE=true y el registro abierto.
import { createRequire } from 'node:module'; const { chromium } = createRequire(new URL('../../../../e2e/', import.meta.url))('playwright');
const [B, out] = process.argv.slice(2), b = await chromium.launch(), st = Date.now();
const people = [['Uxía', 'crab', 'f'], ['Brais', 'octopus', 'm'], ['Antía', 'empanada', 'f'], ['Xoel', 'granary', 'm'], ['Noa', 'barnacle', 'f']];
const P = {};
for (const [name, piece, address] of people) {
  const c = await b.newContext({ locale: 'es-ES', viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, colorScheme: 'light', reducedMotion: 'reduce' }), p = await c.newPage();
  await p.goto(B + '/hello');
  const call = P[name] = Object.assign((method, path, body) => p.evaluate(async ([m, u, d]) => {
    const r = await fetch('/api' + u, { method: m, headers: { 'X-Requested-With': 'ptaspoly', 'Content-Type': 'application/json' }, body: d ? JSON.stringify(d) : undefined });
    const j = await r.json().catch(() => null); if (!r.ok) throw new Error(`${m} ${u} ${r.status} ${JSON.stringify(j)}`); return j;
  }, [method, path, body]), { p });
  await call('POST', '/auth/register', { email: `fin${piece}${st}@example.com`, password: 'una frase bastante larga', display_name: name, piece, address, accept_legal: true, adult: true });
}
const me = P['Uxía'], g = await me('POST', '/games', { name: 'Partida de los domingos', settings: { max_players: 6 } });
for (const [n] of people.slice(1)) await P[n]('POST', `/games/${g.id}/join`, {});
let G = await me('POST', `/games/${g.id}/start`); const id = (n) => G.participants.find((x) => x.name === n).engine_id;
const now = () => me('GET', `/games/${g.id}`), sq = (await now()).board.squares.filter((s) => s.price).map((s) => s.id);
const own = { 'Uxía': [0, 1, 5, 6, 7, 12, 20, 21], Brais: [2, 3, 8, 14], 'Antía': [9, 10, 15] }, properties = {};
for (const [n, l] of Object.entries(own)) for (const i of l) properties[sq[i]] = { owner: id(n) };
await me('POST', `/test/games/${g.id}/state`, { players: { [id('Uxía')]: { cash: 2310 }, [id('Brais')]: { cash: 940 }, [id('Antía')]: { cash: 385 } }, properties });
for (const n of ['Noa', 'Xoel']) await P[n]('POST', `/games/${g.id}/actions`, { type: 'resign', version: (await now()).version });
const end = JSON.parse(JSON.stringify(await now()));
// el final por rondas y la bancarrota de Noa se piden al servidor ya acabado: solo cambian esos dos textos
const rows = [['Uxía', 1, 4120], ['Brais', 2, 1870], ['Antía', 3, 905], ['Xoel', 4, 0, 'bankrupt'], ['Noa', 5, 0, 'resigned']].map(([n, place, worth, o]) => ({ participant_id: end.participants.find((x) => x.name === n).id, place, worth, out: o ?? null }));
const done = (j) => { j.status = 'finished'; j.my_turn = false; j.allowed_actions = []; j.winner_participant_id = rows[0].participant_id; j.standings = { reason: 'max_rounds', round: 20, rows }; return j; };
await me.p.route(`**/api/games/${g.id}`, async (r) => { const o = await r.fetch(); await r.fulfill({ response: o, json: done(await o.json()) }); });
await me.p.evaluate(() => { localStorage.setItem('ptaspoly.onboarding', 'done'); });
for (const [size, w, h] of [['movil', 390, 844], ['pc', 1280, 820]]) for (const look of ['lista', 'podio']) {
  await me.p.setViewportSize({ width: w, height: h });
  await me.p.goto(`${B}/games/${g.id}${look === 'podio' ? '?look=podium' : ''}`); await me.p.locator('.end').waitFor();
  for (const n of ['Vale', 'Entendido', 'Ver el final']) { const x = me.p.getByRole('button', { name: n, exact: true }); if (await x.isVisible().catch(() => false)) await x.click(); }
  await me.p.waitForTimeout(700); await me.p.screenshot({ path: `${out}-${size}-${look}.png` });
}
await b.close();
