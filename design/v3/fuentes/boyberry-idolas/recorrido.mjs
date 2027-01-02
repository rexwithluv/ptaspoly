// El recorrido entero, jugando de verdad: cópialo a e2e/ y lánzalo como scenarios.mjs; después, recorrido.py junta las fotos
// Rule scenarios against the docker compose stack started with PTASPOLY_TEST_MODE=true:
//   PTASPOLY_TEST_MODE=true docker compose up -d && node e2e/scenarios.mjs
// Scripted dice (POST /test/dice) and game set-up (POST /test/games/<id>/state) reach rare
// situations at once: Cruising, building and selling, a debt the bank settles, step-by-step
// animations with "end the turn by itself", and a bankruptcy that ends the game followed
// by a rematch. Also moderation: a report, the administration's queue and a hidden message.
// Everything is still played through the real interface.
import { execSync } from 'node:child_process';
import AxeBuilder from '@axe-core/playwright';
import { chromium } from 'playwright';
import { totp } from './totp.mjs';

const BASE = process.env.BASE_URL ?? 'http://localhost:8080';
const API = `${new URL(BASE).pathname.replace(/\/$/, '')}/api`;
const SHOTS = process.env.SHOTS_DIR ?? 'e2e/screenshots';
const sh = (cmd) => execSync(cmd, { encoding: 'utf8' });
const invite = () => sh('docker compose exec -T backend python -m ptaspoly_api.cli create-invite').match(/Code: (\S+)/)[1];
const assert = (cond, msg) => { if (!cond) throw new Error('ASSERTION FAILED: ' + msg); };
const log = (msg) => console.log('✓ ' + msg);
const sql = (q) => sh(`docker compose exec -T mariadb mariadb -uptaspoly -p"$\{MARIADB_PASSWORD:-ptaspoly-dev-password\}" ptaspoly -N -e "${q}"`);
const stamp = Date.now();
sql('DELETE FROM rate_limit_hits'); // registrations are limited per IP
const browser = await chromium.launch();

async function newPlayer(name) {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, deviceScaleFactor: 2, locale: 'es-ES' });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => console.error(`[${name}] page error:`, e.message));
  await page.goto(`${BASE}/invite/${invite()}`);
  await page.getByLabel('Nombre visible').fill(name);
  await page.getByLabel('Correo electrónico').fill(`${name.toLowerCase()}.sc.${stamp}@example.com`);
  await page.getByLabel('Contraseña').fill('una frase bastante larga');
  await page.getByRole('radio', { name: /En femenino/ }).check();
  for (const box of await page.getByRole('checkbox').all()) await box.check(); // terms and 18+
  await page.getByRole('button', { name: 'Crear cuenta' }).click();
  await page.waitForURL(/\/welcome/);
  await page.locator('.practice').getByRole('button', { name: 'Ahora no' }).click();
  await page.waitForURL(new RegExp(`${BASE}/?$`));
  return { name, page };
}

/** chooses one of the options of a group in Ajustes, pressing its box: the radio itself is not drawn */
async function pick(page, group, name) {
  const g = page.getByRole('group', { name: group });
  await g.locator('label', { has: page.getByRole('radio', { name, exact: true }) }).click();
  assert(await g.getByRole('radio', { name, exact: true }).isChecked(), `«${name}» is chosen in «${group}»`);
}
/** call the API as this player (same session cookie) */
async function api(p, method, path, body) {
  const res = await p.page.evaluate(async ([url, method, body]) => {
    const r = await fetch(url, {
      method, credentials: 'same-origin',
      headers: { 'X-Requested-With': 'ptaspoly', ...(body ? { 'Content-Type': 'application/json' } : {}) },
      body: body ? JSON.stringify(body) : undefined
    });
    const text = await r.text();
    return { status: r.status, body: text ? JSON.parse(text) : null };
  }, [`${API}${path}`, method, body ?? null]);
  assert(res.status < 300, `${method} ${path} -> ${res.status} ${JSON.stringify(res.body)}`);
  return res.body;
}

/** click a game action and wait until its animation has played */
async function act(page, name) {
  await page.getByRole('button', { name }).click();
  await page.locator('.layout[data-animating="true"]').waitFor({ timeout: 5000 }).catch(() => {});
  await dismiss(page);
}

/** wait for animations, then close card / "while you were away" overlays */
async function dismiss(page) {
  // a player with step-by-step animations: skip to the end
  const skip = page.getByRole('button', { name: 'Ver el final' });
  for (let i = 0; i < 20 && !(await page.locator('.layout[data-animating="false"]').count()); i++) {
    if (await skip.isVisible().catch(() => false)) await skip.click().catch(() => {});
    await page.waitForTimeout(250);
  }
  await page.locator('.layout[data-animating="false"]').waitFor({ timeout: 20000 }).catch(() => {});
  for (let i = 0; i < 12; i++) {
    let closed = false;
    for (const label of ['Vale', 'Entendido']) {
      const b = page.getByRole('button', { name: label, exact: true });
      if (await b.isVisible().catch(() => false)) { await b.click().catch(() => {}); closed = true; }
    }
    if (!closed && !(await page.locator('[role=dialog]').count())) return;
    await page.waitForTimeout(300);
  }
}

async function open(p, gid) {
  await p.page.goto(`${BASE}/games/${gid}`);
  await p.page.getByRole('tab', { name: 'Historial' }).waitFor();
  await p.page.waitForTimeout(300);
  await dismiss(p.page);
}

/** a started two-player game: returns ids and who plays first */
async function startGame(players, boardId = 'default', settings = undefined) {
  const [ana, bea] = players;
  const { id } = await api(ana, 'POST', '/games', { name: 'Viernes de fiesta', board_id: boardId, settings });
  await api(bea, 'POST', `/games/${id}/join`, {});
  const game = await api(ana, 'POST', `/games/${id}/start`);
  const engine = (p) => game.participants.find((x) => x.name === p.name).engine_id;
  const currentName = game.participants.find((x) => x.id === game.current_participant_id).name;
  const first = players.find((p) => p.name === currentName);
  const second = players.find((p) => p !== first);
  return { gid: id, first, second, eid: { [first.name]: engine(first), [second.name]: engine(second) } };
}

/** poll until fn returns something truthy (or give up after ms) */
async function until(fn, ms) {
  const end = Date.now() + ms;
  for (;;) {
    const value = await fn();
    if (value || Date.now() > end) return value;
    await new Promise((r) => setTimeout(r, 500));
  }
}

const stateOf = async (p, gid) => (await api(p, 'GET', `/games/${gid}`)).state;
const playerIn = (state, eid) => state.players.find((x) => x.id === eid);

const ana = await newPlayer('Ana');
const bea = await newPlayer('Bea');
// on any failure, keep a picture of both screens
process.on('uncaughtException', async (e) => {
  console.error(e);
  for (const p of [ana, bea]) await p.page.screenshot({ path: `${SHOTS}/fail-scenario-${p.name}.png`, fullPage: true }).catch(() => {});
  process.exit(1);
});
log('2 accounts registered');

for (const p of [ana, bea]) { await api(p, 'PATCH', '/me', { ui_prefs: { theme: 'tradicional', dark: 'light', festive: false, motion: 'reduced' } }); await p.page.setViewportSize({ width: 390, height: 844 }); }
const snap = async (p, name) => { await p.page.waitForTimeout(450); await p.page.screenshot({ path: `${SHOTS}/rec-${name}.png` }); };
const ruin = async (atOnce) => {
  const G = await startGame([bea, ana], 'boyberry', { rules: { divine_pardon: true, prayer_at_once_for_two: atOnce } });
  const a = G.first, b = G.second, me = G.eid[a.name];
  await api(a, 'POST', `/test/games/${G.gid}/state`, { players: { [me]: { cash: 10, position: 0 } } });
  await api(a, 'POST', '/test/dice', { rolls: [[1, 3]] });
  await api(a, 'POST', `/games/${G.gid}/actions`, { type: 'roll', version: (await api(a, 'GET', `/games/${G.gid}`)).version });
  await open(a, G.gid);
  const card = a.page.getByRole('region', { name: 'Perdón divino' });
  await card.waitFor();
  return { G, a, b, card, top: () => card.evaluate((e) => scrollTo(0, e.getBoundingClientRect().top + scrollY - 110)) };
};
const pray = async ({ a, card, top }, idol, tag) => {
  await top(); if (tag) await snap(a, '1');
  await card.getByText(idol).click();
  await card.getByRole('button', { name: 'Confesarme' }).click();
  await top(); if (tag) await snap(a, '2');
  for (let n = 0; n < 3; n++) await card.locator('button.option').first().click();
  await top(); if (tag) await snap(a, '3');
  await card.getByRole('button', { name: `Rezar a ${idol}` }).click();
};
const answer = async (x, idol, heard, name) => {
  await api(x.a, 'POST', `/test/games/${x.G.gid}/prayer`, { heard });
  const d = x.a.page.getByRole('dialog', { name: new RegExp(idol) });
  await d.waitFor({ timeout: 15000 }); await snap(x.a, name);
  return d;
};
{
  const x = await ruin(false);
  await pray(x, 'Bad Gyal', true);
  const mine = x.a.page.getByText('Le estás rezando a Bad Gyal').first();
  await mine.waitFor(); await mine.evaluate((e) => scrollTo(0, e.getBoundingClientRect().top + scrollY - 250)); await snap(x.a, '4');
  await open(x.b, x.G.gid);
  const seen = x.b.page.getByText('le está rezando a Bad Gyal').first();
  await seen.waitFor(); await seen.evaluate((e) => scrollTo(0, e.getBoundingClientRect().top + scrollY - 250)); await snap(x.b, '5');
  const d = await answer(x, 'Bad Gyal', true, '6');
  await d.getByRole('button', { name: 'Amén, reina' }).click(); await d.waitFor({ state: 'hidden' });
  await x.a.page.getByRole('tab', { name: 'Historial' }).click(); await x.a.page.evaluate(() => scrollTo(0, 0)); await snap(x.a, '9');
}
{ const x = await ruin(false); await pray(x, 'Ariana Grande'); await until(async () => (await stateOf(x.a, x.G.gid)).prayer?.status === 'praying', 10000); await answer(x, 'Ariana Grande', false, '7'); }
{ const x = await ruin(true); await pray(x, 'Lady Gaga'); await x.a.page.getByRole('dialog', { name: /Lady Gaga/ }).waitFor({ timeout: 15000 }); await snap(x.a, '8'); }
await browser.close();
