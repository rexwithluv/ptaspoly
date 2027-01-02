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
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, locale: 'es-ES' });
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
  const { id } = await api(ana, 'POST', '/games', { name: `Escenario ${boardId}`, board_id: boardId, settings });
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
// SCENARIOS_PART=1 or 2: only half of them, for two computers at once (.github/workflows/ci.yml). They cannot share a
// server: the scripted dice are one queue for all its games
const HALF = process.env.SCENARIOS_PART;
if (HALF && !['1', '2'].includes(HALF)) throw new Error(`unknown SCENARIOS_PART: ${HALF}`);

if (HALF !== '2') {

// ================================================================ game A: default board
const A = await startGame([ana, bea]);
const P = A.first, Q = A.second;
const pid = A.eid[P.name], qid = A.eid[Q.name];

// ---------------------------------------------------------------- Cruising
await api(P, 'POST', `/test/games/${A.gid}/state`, { players: { [pid]: { position: 26 } } });
await api(P, 'POST', '/test/dice', { rolls: [[2, 2]] });
await open(P, A.gid);
await act(P.page, 'Tirar los dados');
let state = await stateOf(P, A.gid);
assert(playerIn(state, pid).in_jail, 'landing on "¡A Cruising!" sends you to Cruising');
await P.page.getByRole('tab', { name: 'Historial' }).click();
await P.page.locator('.history').getByText('¡Te fuiste de Cruising!').first().waitFor({ timeout: 10000 });
// tapping that corner tells who is inside and who is only passing by
await P.page.getByRole('button', { name: /^Cruising/ }).click();
{
  const sheet = P.page.getByRole('dialog', { name: /^Cruising/ });
  const box = (title) => sheet.locator('section').filter({ has: P.page.getByRole('heading', { name: title }) });
  await box('De Cruising').getByText('Tú', { exact: true }).waitFor();
  await box('Solo de visita').getByText('Nadie ahora mismo').waitFor();
  await sheet.getByText('pagar 50 ptas').waitFor();
  await sheet.getByRole('button', { name: 'Cerrar' }).click();
}
await act(P.page, /^Terminar turno/);
log(`${P.name} went to Cruising, and the corner says who is there`);

// ---------------------------------------------------------------- step by step + end the turn by itself
await Q.page.goto(`${BASE}/settings#p-play`);
await Q.page.getByRole('heading', { name: 'Al jugar', exact: true }).waitFor();
await pick(Q.page, 'Velocidad de las animaciones', 'Paso a paso');
await Q.page.getByRole('checkbox', { name: 'Terminar el turno solo' }).check();
await api(Q, 'POST', '/test/dice', { rolls: [[1, 3]] }); // 0 -> 4: a tax, nothing to decide
await open(Q, A.gid);
await Q.page.getByRole('button', { name: 'Tirar los dados' }).click();
const next = Q.page.getByRole('button', { name: /^Siguiente/ });
await next.waitFor({ timeout: 10000 });
await Q.page.screenshot({ path: `${SHOTS}/scenario-step.png` });
for (let i = 0; i < 10 && (await next.isVisible().catch(() => false)); i++) {
  await next.click();
  await Q.page.waitForTimeout(300);
}
await Q.page.getByText(/Terminando el turno en/).waitFor({ timeout: 10000 });
state = await until(async () => {
  const st = await stateOf(Q, A.gid);
  return st.players[st.current].id === pid ? st : null;
}, 15000);
assert(state, 'the turn ended by itself');
log(`${Q.name} played step by step and the turn ended by itself`);

// ---------------------------------------------------------------- leave Cruising by paying
await open(P, A.gid);
assert(await P.page.getByText('Estás de Cruising').isVisible(), 'in-Cruising hint');
await P.page.getByRole('button', { name: /^Pagar 50 ptas del taxi/ }).click();
await dismiss(P.page);
// the server answers in its own time: wait for it rather than reading the state at once
assert(await until(async () => !playerIn(await stateOf(P, A.gid), pid).in_jail, 8000), 'paid the taxi');
log(`${P.name} paid the taxi out of Cruising`);

// ---------------------------------------------------------------- build, then sell (with confirmation)
await api(P, 'POST', `/test/games/${A.gid}/state`, {
  properties: { s03: { owner: pid }, s04: { owner: pid }, s05: { owner: pid } }
});
await open(P, A.gid);
await P.page.getByRole('tab', { name: 'Propiedades' }).click();
const row = P.page.locator('.prop-row', { hasText: 'Paseo da Corredoira' });
await row.getByRole('button', { name: /^\+ casiña/ }).click();
assert(await until(async () => (await stateOf(P, A.gid)).properties.s03.level === 1, 8000), 'built a casiña');
await row.getByRole('button', { name: /^Vender/ }).click();
const confirm = P.page.getByRole('alertdialog');
assert((await confirm.innerText()).includes('la mitad de lo que costó'), 'selling explains what you lose');
await confirm.getByRole('button', { name: /^Vender/ }).click();
assert(await until(async () => (await stateOf(P, A.gid)).properties.s03.level === 0, 8000), 'sold it back');
log(`${P.name} built a casiña and sold it after confirming`);

// ---------------------------------------------------------------- the whole group with one button (#323)
{
  const levels = async () => { const s = await stateOf(P, A.gid); return ['s03', 's04', 's05'].map((id) => s.properties[id].level).join(); };
  const cash = async () => playerIn(await stateOf(P, A.gid), pid).cash;
  const all = P.page.locator('.all');
  const before = await cash();
  await all.getByRole('button', { name: /^\+1 casiña en cada calle · 150/ }).click();
  assert(await until(async () => (await levels()) === '1,1,1', 8000), `a casiña in every street: ${await levels()}`);
  assert(await cash() === before - 150, 'paid once, for the three');
  // one ahead of the others: the button levels them
  await row.getByRole('button', { name: /^\+ casiña/ }).click();
  await all.getByRole('button', { name: /^Igualar las calles · 100/ }).click();
  assert(await until(async () => (await levels()) === '2,2,2', 8000), `levelled: ${await levels()}`);
  // not enough for the three: it builds none, and says how much is missing
  await api(P, 'POST', `/test/games/${A.gid}/state`, { players: { [pid]: { cash: 90 } } });
  await open(P, A.gid);
  await P.page.getByRole('tab', { name: 'Propiedades' }).click();
  assert(await all.getByRole('button').isDisabled() && /Te faltan 60 ptas para ponerla en las tres/.test(await all.innerText()), `says what is missing: ${await all.innerText()}`);
  await P.page.screenshot({ path: `${SHOTS}/scenario-build-group.png` });
  await P.page.getByRole('tab', { name: 'Historial' }).click();
  await P.page.getByText(/Construiste una casiña en cada calle de Tui/).first().waitFor();
  await P.page.getByText(/Igualaste las calles de Tui/).first().waitFor();
  await api(P, 'POST', `/test/games/${A.gid}/state`, { properties: { s03: { owner: pid }, s04: { owner: pid }, s05: { owner: pid } }, players: { [pid]: { cash: before } } });
  log(`${P.name} built in a whole group with one button, levelled it and saw what was missing`);
}

// ---------------------------------------------------------------- «Lo mío» under the board (#151)
const mineText = async () => (await P.page.locator('.board-col .mine').textContent()).replace(/\s+/g, ' ');
await open(P, A.gid);
assert(/Tui 3\/3 completo/.test(await mineText()), `the whole group, counted and marked: ${await mineText()}`);
await api(P, 'POST', `/test/games/${A.gid}/state`, { properties: { s05: { owner: qid, mortgaged: true }, s04: { owner: pid, mortgaged: true } } });
await open(P, A.gid);
assert(/Tui 2\/3 1 hipotecada/.test(await mineText()), `two of three, one mortgaged: ${await mineText()}`);

// ---------------------------------------------------------------- the other ways to see your properties (#184)
const seeAs = async (name) => {
  await P.page.goto(`${BASE}/settings#p-play`);
  const saved = P.page.waitForResponse((r) => r.url().endsWith('/api/me') && r.request().method() === 'PATCH');
  await pick(P.page, 'Cómo ver tus propiedades', name);
  assert((await saved).ok(), `saved: ${name}`);
  await open(P, A.gid);
  await P.page.getByRole('tab', { name: 'Propiedades' }).click();
};
await seeAs('Tarjetas');
const cardOf = (name) => P.page.locator('.view .deed', { hasText: name });
await cardOf('Paseo da Corredoira').getByRole('button', { name: /^Hipotecar/ }).waitFor();
assert(/Hipotecada/.test(await cardOf('Rúa Tide').innerText().then((x) => x.replace(/HIPOTECADA/, 'Hipotecada'))), 'cards: the mortgaged one says so');
// three of a group: one row, which slides on a phone instead of filling it (a group of two stays as it was)
await api(P, 'POST', `/test/games/${A.gid}/state`, { properties: { s05: { owner: pid, mortgaged: false } } });
await P.page.setViewportSize({ width: 375, height: 800 });
await open(P, A.gid);
await P.page.getByRole('tab', { name: 'Propiedades' }).click();
const strip = P.page.locator('.view .one-row').first();
await strip.waitFor();
const inRow = await strip.evaluate((e) => ({ tops: new Set([...e.children].map((c) => Math.round(c.getBoundingClientRect().top))).size, n: e.children.length, slides: e.scrollWidth > e.clientWidth }));
assert(inRow.n >= 3 && inRow.tops === 1 && inRow.slides, `cards: ${inRow.n} of a group in one row that slides (${JSON.stringify(inRow)})`);
await P.page.screenshot({ path: `${SHOTS}/scenario-props-cards-row.png` });
// one is missing: its gap says whose it is, and proposing starts from a fair deal worked out by the server
await api(P, 'POST', `/test/games/${A.gid}/state`, { properties: { s05: { owner: qid, mortgaged: false } }, players: { [pid]: { cash: 1500 }, [qid]: { cash: 1500 } } });
await open(P, A.gid);
await P.page.getByRole('tab', { name: 'Propiedades' }).click();
const hole = strip.locator('.gap', { hasText: 'Praza do Concello' });
assert((await hole.innerText()).includes(`Es de ${Q.name}`), 'cards: the gap says whose it is');
await P.page.screenshot({ path: `${SHOTS}/scenario-props-cards-gap.png` });
await hole.getByRole('button', { name: 'Proponer trato por Praza do Concello' }).click();
await P.page.getByRole('heading', { name: 'Trato sugerido' }).waitFor();
const draft = await P.page.locator('.trades .sum .rows').innerText();
assert(/Praza do Concello/.test(draft) && /ptas/.test(draft), `a fair deal, ready to review: ${draft}`);
await P.page.screenshot({ path: `${SHOTS}/scenario-trade-suggested.png` });
await P.page.setViewportSize({ width: 1280, height: 900 });
await api(P, 'POST', `/test/games/${A.gid}/state`, { properties: { s05: { owner: qid, mortgaged: true } } });
await seeAs('La mesa');
const pile = P.page.locator('.pile', { hasText: '2 de 3' });
await pile.click();
assert(await pile.getAttribute('aria-expanded') === 'true', 'table: the pile opens');
await P.page.getByRole('region', { name: 'Tui', exact: true }).getByRole('button', { name: /^Hipotecar/ }).waitFor();
await seeAs('Escrituras');
await P.page.getByText('Te falta Praza do Concello').waitFor();
await P.page.screenshot({ path: `${SHOTS}/scenario-props-deeds.png` });
await P.page.getByRole('button', { name: 'Proponer trato por Praza do Concello' }).click();
assert(await P.page.getByRole('tab', { name: /Tratos/ }).getAttribute('aria-selected') === 'true', 'proposing opens the trades');
await P.page.locator('.trades').getByText('Praza do Concello').first().waitFor();
await seeAs('Lista');
await P.page.locator('.prop-row', { hasText: 'Paseo da Corredoira' }).waitFor();
log(`${P.name} sees their properties as cards, on the table and as title deeds, and proposes a trade from there`);
await api(P, 'POST', `/test/games/${A.gid}/state`, { properties: { s04: { owner: pid }, s05: { owner: pid } } });
log(`${P.name} sees what is theirs under the board`);

// ---------------------------------------------------------------- a trade with the new form (#183): table on a computer, steps on a phone
await api(P, 'POST', `/test/games/${A.gid}/state`, { properties: { s01: { owner: pid }, s02: { owner: qid }, s09: { owner: pid } } });
await open(P, A.gid);
await P.page.getByRole('tab', { name: /Tratos/ }).click();
const pbox = P.page.locator('.trades');
// the one begun from «Propiedades» is still there, also after loading the page again (#382)
await pbox.getByText('Praza do Concello').first().waitFor();
await pbox.getByRole('button', { name: 'Cancelar' }).click();
await pbox.getByRole('button', { name: /Proponer intercambio/ }).click();
await pbox.getByRole('button', { name: /Catedral de Tui/ }).click();
await pbox.getByRole('button', { name: 'Añadir 10' }).first().click();
await pbox.getByText('Completas Tui vello.').first().waitFor();
// half made, a look at something else, and back (#382)
await pbox.getByLabel('Nota').fill('Piénsalo');
await P.page.getByRole('tab', { name: /Chat/ }).click();
await P.page.getByLabel('Escribe en el chat').fill('Mira el trato que');
await P.page.getByRole('tab', { name: /Tratos/ }).click();
await pbox.getByText('Completas Tui vello.').first().waitFor();
assert(await pbox.getByLabel('Nota').inputValue() === 'Piénsalo', 'the trade being made is still there after another tab');
await P.page.getByRole('tab', { name: /Chat/ }).click();
assert(await P.page.getByLabel('Escribe en el chat').inputValue() === 'Mira el trato que', 'and so is half a message');
await P.page.getByLabel('Escribe en el chat').fill('');
await P.page.getByRole('tab', { name: /Tratos/ }).click();
await pbox.getByRole('button', { name: new RegExp(`Enviar oferta a ${Q.name}`) }).click();
await P.page.getByText('Oferta enviada').waitFor();
// the other player, on a phone: the counter-offer is the offer received, to change it, on a single screen
await Q.page.setViewportSize({ width: 375, height: 800 });
await open(Q, A.gid);
await Q.page.getByRole('tab', { name: /Tratos/ }).click();
const qbox = Q.page.locator('.trades');
await qbox.getByText(`${P.name} completa Tui vello.`).first().waitFor();
await qbox.getByRole('button', { name: 'Contraoferta' }).click();
await qbox.getByRole('heading', { name: `Contraoferta a ${P.name}` }).waitFor();
const sendCounter = qbox.getByRole('button', { name: 'Enviar contraoferta' });
assert(await sendCounter.isDisabled(), 'the same trade is not a counter-offer');
const get = qbox.getByRole('region', { name: 'Recibes' }), give = qbox.getByRole('region', { name: 'Das' });
await get.getByRole('button', { name: 'Añadir 10' }).click(); // 10 ptas more: 20 in all
await get.getByText('antes 10').waitFor();
await give.getByRole('button', { name: /Quitar Catedral de Tui/ }).click();
await give.getByText('quitada').waitFor();
assert(await sendCounter.isDisabled(), 'with nothing on one side it would be a gift');
await give.getByRole('button', { name: /Deshacer/ }).click();
await get.getByRole('button', { name: `Añadir algo de ${P.name}` }).click();
await get.getByRole('button', { name: /Praia da Ladeira/ }).click();
await get.getByRole('button', { name: 'Cerrar' }).click();
await get.getByText('añadida').waitFor();
// on a phone the board is another tab: what was changed waits here (#382)
await Q.page.getByRole('tab', { name: /Tablero/ }).click();
await Q.page.locator('.trades').waitFor({ state: 'detached' });
await Q.page.getByRole('tab', { name: /Tratos/ }).click();
await get.getByText('añadida').waitFor();
await get.getByText('antes 10').waitFor();
await qbox.getByText(/Pides también\s*Praia da Ladeira\s*y 10 ptas más\./).waitFor();
await Q.page.screenshot({ path: `${SHOTS}/scenario-counter-phone.png`, fullPage: true });
await sendCounter.click();
await Q.page.getByText('Contraoferta enviada').waitFor();
await qbox.getByText(`Tu contraoferta a ${P.name}`).waitFor();
await Q.page.setViewportSize({ width: 1280, height: 900 });
await open(P, A.gid);
await P.page.getByRole('tab', { name: /Tratos/ }).click();
// it says it is a counter-offer and what changes; what was offered before is still there to read
const answer = pbox.locator('.offer.in');
await answer.getByText(`${Q.name} te hace una contraoferta`).waitFor();
await answer.getByText('nueva').waitFor();
await answer.getByText('antes 10').waitFor();
await pbox.locator('.past li').first().getByText('Con contraoferta').waitFor();
await pbox.locator('.past li').first().getByText(/Dabas 10 ptas/).waitFor();
await P.page.screenshot({ path: `${SHOTS}/scenario-counter-answer.png` });
await pbox.getByRole('button', { name: 'Aceptar' }).click();
await P.page.getByRole('alertdialog').getByRole('button', { name: 'Aceptar' }).click();
assert(await until(async () => (await stateOf(P, A.gid)).properties.s02.owner === pid, 8000), 'the trade went through');
log(`${P.name} and ${Q.name} traded: an offer from a computer, a counter-offer on a phone with what changes in words, and yes`);

// tapping a street names who has each one of its colour, and says when someone has the whole group
await open(P, A.gid);
await P.page.getByRole('tab', { name: 'Historial' }).click();
await P.page.locator('button.chip', { hasText: 'Catedral de Tui' }).first().click();
const sheet = P.page.getByRole('dialog');
await sheet.getByRole('heading', { name: 'Tui vello' }).waitFor();
await sheet.getByText('Tienes el grupo completo.').waitFor();
await sheet.getByRole('button', { name: 'Cerrar' }).last().click();
log(`${P.name} sees who has each street of the colour, and that the group is whole`);

// ---------------------------------------------------------------- a debt the bank settles
await api(P, 'POST', `/test/games/${A.gid}/state`, {
  players: { [pid]: { cash: 600 } },
  properties: { s07: { owner: qid, level: 5 }, s21: { owner: pid } }
});
await api(P, 'POST', '/test/dice', { rolls: [[1, 2]] }); // 10 -> 13: Bea's iglesia
await open(P, A.gid);
await act(P.page, 'Tirar los dados');
await P.page.getByText('Te toca pagar').waitFor();
await P.page.screenshot({ path: `${SHOTS}/scenario-debt.png` });
// on a phone the card starts below the board: the bar says what you owe, on any tab, and takes you there
await P.page.setViewportSize({ width: 375, height: 800 });
await P.page.getByRole('tab', { name: 'Propiedades' }).click();
await P.page.locator('.actionbar').getByRole('button', { name: /^Te toca pagar \d/ }).click();
assert(await until(async () => (await P.page.locator('.actionbar').count()) === 0, 4000), 'the bar leaves once the debt is in view');
assert(await P.page.locator('.debt h2').evaluate((h) => { const r = h.getBoundingClientRect(); return r.top > 0 && r.bottom < innerHeight - 80; }), 'the debt card is on the screen');
await P.page.setViewportSize({ width: 1280, height: 900 });
// before pressing it, the card says exactly what the bank would do (the engine's own preview)
const { liquidation_preview: preview } = await api(P, 'GET', `/games/${A.gid}`);
assert(preview && !preview.bankrupt && preview.steps.length > 0, 'the bank shows what it would do');
const debtCard = P.page.locator('.debt');
await debtCard.getByText('Te quedan').waitFor();
assert((await debtCard.locator('.steps li').count()) === preview.steps.length, 'one line per step');
assert((await debtCard.locator('.sum').innerText()).includes(`${preview.left} ptas`), 'what is left, as the preview says');
// the squares in the breakdown open their sheet, like in the chat and the history
await debtCard.locator('.steps').getByRole('button').first().click();
await P.page.getByRole('dialog').getByRole('button', { name: 'Cerrar', exact: true }).click();
// doing it yourself: what you have of what you owe
await debtCard.getByRole('tab', { name: 'Lo hago yo' }).click();
await debtCard.getByText(/^Llevas /).waitFor();
await debtCard.getByRole('tab', { name: 'Que lo haga el banco' }).click();
await P.page.getByRole('button', { name: 'Que lo haga el banco' }).click();
await P.page.getByRole('alertdialog').getByRole('button', { name: 'Que lo haga el banco' }).click();
await dismiss(P.page);
// the bank settles it on the server: wait for that instead of reading the state at once
assert(await until(async () => !(await stateOf(P, A.gid)).debt, 8000), 'the bank settled the debt');
state = await stateOf(P, A.gid);
assert(!state.debt && playerIn(state, pid).cash >= 0 && !playerIn(state, pid).bankrupt, 'debt paid');
assert(Object.values(state.properties).some((x) => x.owner === pid && x.mortgaged), 'by mortgaging');
assert(playerIn(state, pid).cash === preview.left, `the bank did what it said (${playerIn(state, pid).cash} = ${preview.left})`);
log(`${P.name} owed 705 pesetas and the bank settled it by mortgaging`);

// ================================================================ game B: bankruptcy and rematch
const B = await startGame([ana, bea], 'default');
const P2 = B.first, Q2 = B.second;
await api(P2, 'POST', `/test/games/${B.gid}/state`, {
  players: { [B.eid[P2.name]]: { cash: 0 } },
  properties: { s02: { owner: B.eid[Q2.name], level: 5 } }
});
await api(P2, 'POST', '/test/dice', { rolls: [[1, 2]] });
await open(P2, B.gid);
assert(await P2.page.getByRole('button', { name: /^Catedral/ }).count() === 1, 'the Diócesis board in play');
// nothing to sell or mortgage: the debt cannot be paid, so bankruptcy is immediate, and explained
await P2.page.getByRole('button', { name: 'Tirar los dados' }).click();
const notice = P2.page.getByRole('dialog', { name: 'Bancarrota' });
// with step-by-step animations, skip to the end until the notice shows
for (let i = 0; i < 60 && !(await notice.isVisible().catch(() => false)); i++) {
  const skip = P2.page.getByRole('button', { name: 'Ver el final' });
  if (await skip.isVisible().catch(() => false)) await skip.click().catch(() => {});
  await P2.page.waitForTimeout(300);
}
await notice.waitFor({ timeout: 5000 });
const noticeText = await notice.innerText();
assert(/Debías a /.test(noticeText) && /Faltaban/.test(noticeText), 'the notice says what was owed and what was missing');
await P2.page.screenshot({ path: `${SHOTS}/scenario-bankrupt-notice.png` });
const axeNotice = await new AxeBuilder({ page: P2.page }).include('[role="dialog"]').withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
assert(!axeNotice.violations.length, `the notice passes axe: ${axeNotice.violations.map((v) => v.id).join(', ')}`);
await notice.getByRole('button', { name: 'Vale' }).click();
await dismiss(P2.page);
await P2.page.getByText(`¡Ganó ${Q2.name}!`).first().waitFor({ timeout: 15000 });
await P2.page.screenshot({ path: `${SHOTS}/scenario-finished.png` });
log(`${P2.name} went bankrupt and ${Q2.name} won`);
// «¡Revancha!» opens «Nueva partida» filled in with this game: same rules, the same people ticked
await P2.page.getByRole('button', { name: '¡Revancha!' }).click();
await P2.page.waitForURL(/\/games\/new\?revancha=/, { timeout: 10000 });
await P2.page.getByRole('heading', { name: 'Revancha', level: 1 }).waitFor();
const rematchName = P2.page.getByLabel('Nombre de la partida');
await P2.page.waitForFunction(() => /\(revancha\)$/.test(document.querySelector('form input[maxlength="60"]')?.value ?? ''), null, { timeout: 10000 });
const comer = P2.page.getByRole('checkbox', { name: new RegExp(Q2.name) });
assert(await comer.isChecked(), 'the other player comes along by default');
await rematchName.fill('La vuelta');
await comer.uncheck();
// and a bot who was not in that game (#336)
await P2.page.getByRole('button', { name: 'Añadir un bot' }).click();
await P2.page.getByText('con 1 bot').first().waitFor();
await P2.page.getByRole('button', { name: 'Crear la revancha' }).click();
await P2.page.waitForURL((url) => !url.pathname.endsWith('/games/new') && !url.pathname.endsWith(B.gid), { timeout: 10000 });
await P2.page.getByRole('button', { name: /Empezar partida|Unirme/ }).first().waitFor();
const rematchId = P2.page.url().split('/').pop();
const again = await api(P2, 'GET', `/games/${rematchId}`);
assert(again.name === 'La vuelta' && again.participants.length === 2 && again.participants[0].name === P2.name && again.participants[1].is_bot,
  `only who was left ticked, and the bot, is in the rematch: ${again.participants.map((p) => p.name)}`);
log('rematch set up in «Nueva partida», without the player unticked and with a bot');

// ================================================================ game C: your turn in another game (issue #53)
const C = await startGame([ana, bea]);
const X = C.first, Y = C.second;
// Y is looking at a different room when X finishes a turn in C
const { id: elsewhere } = await api(Y, 'POST', '/games', { name: 'Otra sala' });
await Y.page.goto(`${BASE}/games/${elsewhere}`);
await Y.page.getByRole('button', { name: /Empezar partida|Salir de la sala/ }).first().waitFor();
await Y.page.waitForTimeout(1500); // the header has loaded the games that were already waiting
const play = async (type) => {
  const g = await api(X, 'GET', `/games/${C.gid}`);
  return api(X, 'POST', `/games/${C.gid}/actions`, { type, version: g.version });
};
await api(X, 'POST', '/test/dice', { rolls: [[1, 2]] }); // 0 -> 3: a street, not bought
await play('roll');
await play('decline');
await play('end_turn');
// a notice that opens the game, and the header says it is your turn somewhere else
const card = Y.page.locator('.toasts .lead');
const note = card.locator(`a[href$="/games/${C.gid}"]`);
await note.waitFor({ timeout: 15000 });
assert((await note.innerText()).includes('Escenario default'), 'the notice names the game');
await Y.page.locator('header a.turns').getByText(/Te toca en/).waitFor();
await Y.page.screenshot({ path: `${SHOTS}/scenario-turn-elsewhere.png` });
assert(await card.getByRole('button', { name: 'Cerrar aviso' }).isVisible(), 'the notice can be closed with its X');
await note.click();
await Y.page.waitForURL((url) => url.pathname.endsWith(C.gid));
assert(await until(async () => (await card.count()) === 0, 3000), 'opening the game takes the notice away');
log(`${Y.name} heard it was their turn in another game and went there from the notice, which then went away`);

// ================================================================ game D: the USC board talks its own way (#109)
const D = await startGame([ana, bea], 'usc');
const U = D.first, V = D.second, uid = D.eid[U.name];
await api(U, 'POST', `/test/games/${D.gid}/state`, { players: { [uid]: { position: 26 } } });
await api(U, 'POST', '/test/dice', { rolls: [[2, 2]] });
await open(U, D.gid);
await act(U.page, 'Tirar los dados');
assert(playerIn(await stateOf(U, D.gid), uid).in_jail, 'landing on «¡Suspendiste!» sends you to the exam review');
await U.page.getByRole('tab', { name: 'Historial' }).click();
await U.page.locator('.history').getByText('¡Suspendiste! A revisión.').first().waitFor({ timeout: 10000 });
assert(!(await U.page.locator('.history').getByText(/Cruising/).count()), 'no Cruising on the USC board');
await act(U.page, /^Terminar turno/);
// the other player's turn, through the API
const playD = async (type) => {
  const g = await api(V, 'GET', `/games/${D.gid}`);
  return api(V, 'POST', `/games/${D.gid}/actions`, { type, version: g.version });
};
await api(V, 'POST', '/test/dice', { rolls: [[1, 2]] });
await playD('roll');
await playD('decline');
await playD('end_turn');
await open(U, D.gid);
assert(await U.page.getByText('Estás en revisión').isVisible(), 'in-review hint');
await U.page.screenshot({ path: `${SHOTS}/scenario-usc-review.png` });
await U.page.getByRole('button', { name: /^Pagar 50 ptas de tasas/ }).click();
await dismiss(U.page);
assert(await until(async () => !playerIn(await stateOf(U, D.gid), uid).in_jail, 8000), 'paid the fees');
// reopen: the history is then complete, whatever animation speed this player chose earlier
await open(U, D.gid);
await U.page.getByRole('tab', { name: 'Historial' }).click();
await U.page.locator('.history').getByText(/de tasas para salir de la revisión|Pagaste las tasas y saliste de la revisión/).first().waitFor({ timeout: 15000 });
log(`${U.name} failed an exam on the USC board, went to the review and paid the fees`);

// ================================================================ game E: a tied auction, with the new bid card
const E = await startGame([ana, bea]);
const R = E.first, S = E.second;
const playE = async (who, type) => {
  const g = await api(who, 'GET', `/games/${E.gid}`);
  return api(who, 'POST', `/games/${E.gid}/actions`, { type, version: g.version });
};
await api(R, 'POST', '/test/dice', { rolls: [[1, 2]] }); // 0 -> 3: a street nobody owns
await playE(R, 'roll');
await playE(R, 'decline'); // to auction
const { auctions: [auction] } = await api(R, 'GET', `/games/${E.gid}`);
const street = (await api(R, 'GET', `/games/${E.gid}`)).board?.squares?.find((s) => s.id === auction.square);
// R bids the street's price first, through the API
const price = street?.price ?? 60;
await api(R, 'POST', `/games/${E.gid}/auctions/${auction.key}/bid`, { amount: price });
// S, on the card: the quick button «precio de la calle», then + and −: the same amount, later
await open(S, E.gid);
const bidCard = S.page.locator('.auction').first();
await bidCard.getByRole('button', { name: /Tu puja/ }).click();
await bidCard.getByRole('radio', { name: /precio de la calle/ }).click();
await bidCard.getByRole('button', { name: 'Diez más' }).click();
await bidCard.getByRole('button', { name: 'Diez menos' }).click();
await bidCard.getByRole('button', { name: `Pujar ${price} ptas` }).waitFor();
assert(await bidCard.getByRole('radio', { name: /precio de la calle/ }).getAttribute('aria-checked') === 'true', 'the quick bid stays chosen');
// typing a wrong amount says why next to the field and disables the button
await bidCard.getByLabel('O escribe tu cifra').fill('5');
await bidCard.getByText('La puja mínima es de 10 ptas.').waitFor();
assert(await bidCard.getByRole('button', { name: 'Tu puja' }).isDisabled(), 'no bid below the minimum');
await bidCard.getByLabel('O escribe tu cifra').fill(String(price));
await S.page.screenshot({ path: `${SHOTS}/scenario-auction-card.png` });
// Intro in the field bids what is written, and does nothing with an amount that is not valid
await bidCard.getByLabel('O escribe tu cifra').fill('5');
await bidCard.getByLabel('O escribe tu cifra').press('Enter');
await bidCard.getByText('La puja mínima es de 10 ptas.').waitFor();
assert((await api(S, 'GET', `/games/${E.gid}`)).auctions[0]?.my_bid == null, 'Intro does not send a wrong amount');
await bidCard.getByLabel('O escribe tu cifra').fill(String(price));
await bidCard.getByLabel('O escribe tu cifra').press('Enter');
// everyone answered: it closes now, and with a tie the earlier bid wins
const won = await until(async () => (await stateOf(R, E.gid)).properties[auction.square]?.owner, 10000);
assert(won === E.eid[R.name], `a tie goes to whoever bid first (${won})`);
log(`${S.name} matched ${R.name}'s bid on the new card, sent it with Intro, and ${R.name} won the tie by bidding first`);

// ================================================================ two auctions at once: one list, in the board's order (#311)
const L = await startGame([ana, bea]);
const playL = async (who, type) => {
  const g = await api(who, 'GET', `/games/${L.gid}`);
  return api(who, 'POST', `/games/${L.gid}/actions`, { type, version: g.version });
};
for (const [who, roll] of [[L.first, [2, 4]], [L.second, [1, 2]]]) { // the later square goes to auction first
  await api(who, 'POST', '/test/dice', { rolls: [roll] });
  for (const type of ['roll', 'decline', 'end_turn']) await playL(who, type);
}
await open(L.first, L.gid);
const lots = L.first.page.getByRole('region', { name: '2 subastas' });
await lots.getByText('Te faltan 2 pujas').waitFor();
const names = () => lots.locator('.auction .sq').allInnerTexts();
const [near, far] = await names();
const onBoard = (await api(L.first, 'GET', `/games/${L.gid}`)).board.squares.map((s) => s.name.es);
assert(onBoard.indexOf(near) === 3 && onBoard.indexOf(far) === 6, `the board's order, not the arrival's (${near}, ${far})`);
await lots.getByRole('button', { name: `Tu puja: ${near}` }).click();
assert(await lots.locator('input').count() === 1, 'one bid form at a time');
await L.first.page.screenshot({ path: `${SHOTS}/scenario-auction-list.png` });
// on the smallest phone the price goes under the name instead of on top of it
const wide = L.first.page.viewportSize();
await L.first.page.setViewportSize({ width: 320, height: 640 });
const clash = await lots.locator('.what').evaluateAll((all) => all.some((el) => {
  const [a, b] = ['.sq > *, .sq', '.state'].map((q) => el.querySelector(q)?.getBoundingClientRect());
  const chip = [...el.querySelectorAll('.sq *')].reduce((m, x) => Math.max(m, x.getBoundingClientRect().right), a.right);
  return b && b.left < chip && b.top < a.bottom - 2 && b.bottom > a.top + 2;
}));
assert(!clash, 'the name and the price do not overlap at 320 px');
await L.first.page.setViewportSize(wide);
await lots.getByLabel('O escribe tu cifra').fill('40');
await lots.getByLabel('O escribe tu cifra').press('Enter');
await lots.getByText('Te falta 1 puja').waitFor();
assert(JSON.stringify(await names()) === JSON.stringify([far, near]), 'the answered one goes below');
await lots.getByText('Pujaste 40 ptas').waitFor();
await L.first.page.waitForFunction((n) => document.activeElement?.getAttribute('aria-label') === `Tu puja: ${n}`, far);
const axeLots = await new AxeBuilder({ page: L.first.page }).include('.auctions').withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
assert(!axeLots.violations.length, `the list passes axe: ${axeLots.violations.map((v) => v.id).join(', ')}`);
log('two auctions share a list in the order of the board; the answered one goes below and the focus to the next');

// ---------------------------------------------------------------- on autopilot nobody is waited for (#365)
const openLots = async (n) => assert(
  await until(async () => (await api(L.first, 'GET', `/games/${L.gid}`)).auctions.length === n, 20000), `${n} auctions open`);
await api(L.second, 'POST', `/games/${L.gid}/autopilot`, { on: true });
await openLots(1); // the worker closes the one already answered by everyone else
const lone = L.first.page.locator('.auction.card');
// whoever plays step by step (chosen earlier) taps to go on after seeing who won it
const goOn = L.first.page.getByRole('button', { name: /^Siguiente/ });
await lone.or(goOn).first().waitFor();
if (await goOn.isVisible()) await goOn.click();
await lone.getByText('han respondido 0 de 1').waitFor();
await lone.getByRole('button', { name: 'Tu puja' }).click();
await lone.getByRole('button', { name: 'Pasar' }).click(); // the last answer awaited: it closes at once
await openLots(0);
log('an auction does not wait for who is on autopilot, not even one that was already open');

// ---------------------------------------------------------------- «Noche de farolas» (optional rule)
const N = await startGame([ana, bea], 'default', { rules: { streetlights: true } });
const night = N.first;
await api(night, 'POST', `/test/games/${N.gid}/state`, { players: { [N.eid[night.name]]: { cash: 10, position: 0 } } });
await api(night, 'POST', '/test/dice', { rolls: [[1, 3]] }); // to the 200 ptas tax, with 10 ptas and nothing to sell
await open(night, N.gid);
await night.page.getByRole('button', { name: 'Tirar los dados' }).click();
const lamps = night.page.getByRole('region', { name: 'Noche de farolas' });
for (let i = 0; i < 40 && !(await lamps.isVisible().catch(() => false)); i++) {
  const skip = night.page.getByRole('button', { name: 'Ver el final' });
  if (await skip.isVisible().catch(() => false)) await skip.click().catch(() => {});
  await night.page.waitForTimeout(300);
}
await lamps.waitFor({ timeout: 5000 });
assert((await lamps.innerText()).includes('te faltan 190'), 'the card says what is missing');
await night.page.screenshot({ path: `${SHOTS}/scenario-streetlights.png` });
const axeLamps = await new AxeBuilder({ page: night.page }).include('[role="region"]').withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
assert(!axeLamps.violations.length, `the streetlights card passes axe: ${axeLamps.violations.map((v) => v.id).join(', ')}`);
await lamps.getByRole('button', { name: 'Farola 2' }).click();
const after = await until(async () => { const st = await stateOf(night, N.gid); return st.phase !== 'streetlights' ? st : null; }, 10000);
assert(after && after.streetlights_used.includes(N.eid[night.name]), 'the night out is used up');
const out = playerIn(after, N.eid[night.name]);
// the dialog that follows tells how it went: a client paid, or the hospital
const dialog = night.page.getByRole('dialog');
await dialog.waitFor({ timeout: 10000 });
const told = await dialog.innerText();
if (out.bankrupt) assert(/hospital/.test(told), 'a beating ends in hospital and bankruptcy');
else assert(/Cliente|cliente/.test(told) && out.cash >= 0, 'a client paid the debt');
await night.page.screenshot({ path: `${SHOTS}/scenario-streetlights-result.png` });
const axeResult = await new AxeBuilder({ page: night.page }).include('[role="dialog"]').withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
assert(!axeResult.violations.length, `the result passes axe: ${axeResult.violations.map((v) => v.id).join(', ')}`);
log(`${night.name} had a Noche de farolas: ${out.bankrupt ? 'a beating, hospital and bankruptcy' : `a client paid (${out.cash} ptas left)`}`);

// ---------------------------------------------------------------- «Noche de farolas» by choice (streetlights_anytime)
{
  const F = await startGame([ana, bea], 'default', { rules: { streetlights: true, streetlights_anytime: true } });
  const owl = F.first, oid = F.eid[F.first.name];
  await api(owl, 'POST', `/test/games/${F.gid}/state`, { players: { [oid]: { cash: 700 } } });
  await open(owl, F.gid);
  const go = owl.page.getByRole('button', { name: 'Ir a las farolas' });
  await go.waitFor({ timeout: 10000 });
  assert(!(await F.second.page.getByRole('button', { name: 'Ir a las farolas' }).isVisible().catch(() => false)), 'only on your own turn');
  await go.click();
  const ask = owl.page.getByRole('alertdialog');
  await ask.waitFor({ timeout: 5000 });
  assert(/200 ptas/.test(await ask.innerText()), 'the confirmation says what the fair client pays');
  await owl.page.screenshot({ path: `${SHOTS}/scenario-streetlights-go.png` });
  await ask.getByRole('button', { name: 'Salir a la calle' }).click();
  const card = owl.page.getByRole('region', { name: 'Noche de farolas' });
  await card.waitFor({ timeout: 10000 });
  assert((await card.innerText()).includes('No debes nada'), 'the card says you owe nothing');
  await owl.page.screenshot({ path: `${SHOTS}/scenario-streetlights-free.png` });
  const axeFree = await new AxeBuilder({ page: owl.page }).include('[role="region"]').withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
  assert(!axeFree.violations.length, `the free streetlights card passes axe: ${axeFree.violations.map((v) => v.id).join(', ')}`);
  await card.getByRole('button', { name: 'Farola 3' }).click();
  const back = await until(async () => { const st = await stateOf(owl, F.gid); return st.phase !== 'streetlights' ? st : null; }, 10000);
  const me = playerIn(back, oid);
  assert(back.phase === 'awaiting_roll' && !me.bankrupt, 'back to the turn, never bankrupt');
  const result = owl.page.getByRole('dialog');
  await result.waitFor({ timeout: 10000 });
  const told = await result.innerText();
  if (me.cash === 0) assert(/Paliza/.test(told), 'a beating leaves you at 0');
  else assert(/[Cc]liente/.test(told) && me.cash > 700, 'a client paid');
  await owl.page.screenshot({ path: `${SHOTS}/scenario-streetlights-free-result.png` });
  await result.getByRole('button', { name: 'Vale' }).click().catch(() => {});
  assert(!(await go.isVisible().catch(() => false)), 'only once per game');
  log(`${owl.name} went out to the streetlights by choice: ${me.cash === 0 ? 'a beating, 0 ptas, still playing' : `a client paid (${me.cash} ptas)`}`);
}

// ---------------------------------------------------------------- «Perdón divino» (optional rule)
{
  // with the wait: God answers the last two at once unless the game says otherwise (next scenario)
  const D = await startGame([ana, bea], 'default', { rules: { divine_pardon: true, prayer_at_once_for_two: false } });
  const sinner = D.first, other = D.second, sid = D.eid[D.first.name];
  await api(sinner, 'POST', `/test/games/${D.gid}/state`, { players: { [sid]: { cash: 10, position: 0 } } });
  await api(sinner, 'POST', '/test/dice', { rolls: [[1, 3]] }); // to the 200 ptas tax, with 10 ptas and nothing to sell
  await open(sinner, D.gid);
  await sinner.page.getByRole('button', { name: 'Tirar los dados' }).click();
  const confession = sinner.page.getByRole('region', { name: 'Perdón divino' });
  for (let i = 0; i < 40 && !(await confession.isVisible().catch(() => false)); i++) {
    const skip = sinner.page.getByRole('button', { name: 'Ver el final' });
    if (await skip.isVisible().catch(() => false)) await skip.click().catch(() => {});
    await sinner.page.waitForTimeout(300);
  }
  await confession.waitFor({ timeout: 5000 });
  assert((await confession.innerText()).includes('pregunta 1 de 3'), 'the confession goes one situation at a time');
  await sinner.page.screenshot({ path: `${SHOTS}/scenario-pardon-confession.png` });
  const axeConf = await new AxeBuilder({ page: sinner.page }).include('[role="region"]').withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
  assert(!axeConf.violations.length, `the confession passes axe: ${axeConf.violations.map((v) => v.id).join(', ')}`);
  // three answers (whatever comes first), then «Rezar»
  for (let n = 0; n < 3; n++) await confession.locator('button.option').first().click();
  await confession.getByRole('heading', { name: 'Lo que confesaste' }).waitFor();
  await confession.getByRole('button', { name: 'Rezar', exact: true }).click();
  const praying = await until(async () => { const st = await stateOf(sinner, D.gid); return st.prayer?.status === 'praying' ? st : null; }, 10000);
  assert(praying && praying.prayer.answers.length === 3 && praying.prayer.until, 'praying, with the three answers and the time God answers');
  assert(praying.players[praying.current].id !== sid, 'the turn went on to the others');
  await sinner.page.getByRole('heading', { name: 'Estás rezando' }).waitFor({ timeout: 10000 });
  await sinner.page.screenshot({ path: `${SHOTS}/scenario-pardon-praying.png` });
  const axePray = await new AxeBuilder({ page: sinner.page }).include('.praying').withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
  assert(!axePray.violations.length, `the praying card passes axe: ${axePray.violations.map((v) => v.id).join(', ')}`);
  // the others see who is praying, with the time left
  await open(other, D.gid);
  await other.page.getByRole('heading', { name: `${sinner.name} está rezando` }).waitFor({ timeout: 10000 });
  await other.page.screenshot({ path: `${SHOTS}/scenario-pardon-other.png` });
  // and in the history, what they did in each situation
  const evs = await api(other, 'GET', `/games/${D.gid}/events`);
  const said = (evs.events ?? evs).find((e) => e.kind === 'prayer_started');
  assert(said && said.data.answers.length === 3, 'the history keeps the three answers');
  // God answers now (the worker would do it when the time is up): a miracle
  await api(sinner, 'POST', `/test/games/${D.gid}/prayer`, { heard: true });
  const heard = sinner.page.getByRole('dialog', { name: 'Dios te ha escuchado' });
  await heard.waitFor({ timeout: 15000 });
  await sinner.page.screenshot({ path: `${SHOTS}/scenario-pardon-heard.png` });
  const axeHeard = await new AxeBuilder({ page: sinner.page }).include('[role="dialog"]').withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
  assert(!axeHeard.violations.length, `the answer passes axe: ${axeHeard.violations.map((v) => v.id).join(', ')}`);
  await heard.getByRole('button', { name: 'Amén' }).click();
  const after = await stateOf(sinner, D.gid);
  assert(!after.prayer && after.prayers_used.includes(sid) && !playerIn(after, sid).bankrupt, 'the bank paid: still playing, the prayer used up');
  log(`${sinner.name} confessed, prayed while the game went on, and God listened`);
}
{
  // only two left: no wait, God answers at once (yes or no, as it comes) and says why
  const T = await startGame([ana, bea], 'default', { rules: { divine_pardon: true } });
  const sinner = T.first, sid = T.eid[T.first.name];
  await api(sinner, 'POST', `/test/games/${T.gid}/state`, { players: { [sid]: { cash: 10, position: 0 } } });
  await api(sinner, 'POST', '/test/dice', { rolls: [[1, 3]] });
  await api(sinner, 'POST', `/games/${T.gid}/actions`, { type: 'roll', version: (await api(sinner, 'GET', `/games/${T.gid}/state`)).version });
  await open(sinner, T.gid);
  const confession = sinner.page.getByRole('region', { name: 'Perdón divino' });
  await confession.waitFor({ timeout: 15000 });
  for (let n = 0; n < 3; n++) await confession.locator('button.option').first().click();
  await confession.getByRole('button', { name: 'Rezar', exact: true }).click();
  const answer = sinner.page.getByRole('dialog', { name: /Dios te ha contestado al momento/ });
  await answer.waitFor({ timeout: 15000 });
  assert(/«.+»/.test(await answer.locator('.quip').innerText()), 'God says why there was no wait');
  await sinner.page.screenshot({ path: `${SHOTS}/scenario-pardon-two.png` });
  const axeTwo = await new AxeBuilder({ page: sinner.page }).include('[role="dialog"]').withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
  assert(!axeTwo.violations.length, `the quick answer passes axe: ${axeTwo.violations.map((v) => v.id).join(', ')}`);
  await answer.getByRole('button').click();
  assert((await stateOf(sinner, T.gid)).prayer?.status !== 'praying', 'nobody is left waiting');
  log(`with only two left, God answered ${sinner.name} at once`);
}

} // first half

if (HALF !== '1') {
// ================================================================ game F: updates shown once and in order
// The live stream and coming back to the tab can ask for the same change at the same time: it
// must be animated once (one roll of the dice heard, the piece walking its steps once).
// an earlier scenario left one of them playing step by step and ending turns by itself: back to normal
for (const p of [ana, bea]) {
  await p.page.goto(`${BASE}/settings#p-play`);
  await p.page.getByRole('heading', { name: 'Al jugar', exact: true }).waitFor();
  await pick(p.page, 'Velocidad de las animaciones', 'Normal');
  await p.page.getByRole('checkbox', { name: 'Terminar el turno solo' }).uncheck();
  await until(async () => { const u = (await api(p, 'GET', '/me')).ui_prefs; return u.speed === 'normal' && !u.auto_end; }, 5000);
}
const F = await startGame([ana, bea]);
const mover = F.first, watcher = F.second;
// count the sounds the page really makes: dice are 7 bursts of noise, each step of a piece one tone
const soundStub = () => {
  const real = window.AudioContext;
  window.__sounds = { noise: 0, tone: 0, chime: 0 };
  window.AudioContext = class extends real {
    createBufferSource() { window.__sounds.noise++; return super.createBufferSource(); }
    createOscillator() {
      window.__sounds.tone++;
      const o = super.createOscillator();
      const set = o.frequency.setValueAtTime.bind(o.frequency);
      o.frequency.setValueAtTime = (f, t) => { if (f === 523) window.__sounds.chime++; return set(f, t); }; // the chime starts on C5
      return o;
    }
  };
  // the test decides whether the tab is on screen, and can move the clock forward
  window.__vis = 'visible';
  window.__focus = true; // the tab in front
  document.hasFocus = () => window.__focus;
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => window.__vis });
  Object.defineProperty(document, 'hidden', { configurable: true, get: () => window.__vis === 'hidden' });
  const now = Date.now.bind(Date);
  window.__skew = 0;
  Date.now = () => now() + window.__skew;
};
const setVisible = (page, visible, skew = 0) => page.evaluate(([v, k]) => {
  window.__skew += k;
  window.__vis = v ? 'visible' : 'hidden';
  document.dispatchEvent(new Event('visibilitychange'));
}, [visible, skew]);
const sounds = (page) => page.evaluate(() => ({ ...window.__sounds }));
const resetSounds = (page) => page.evaluate(() => { window.__sounds = { noise: 0, tone: 0, chime: 0 }; });
await watcher.page.addInitScript(soundStub);
await open(watcher, F.gid);
await resetSounds(watcher.page);
await api(mover, 'POST', '/test/dice', { rolls: [[1, 2]] }); // 0 -> 3: three steps
const fg = await api(mover, 'GET', `/games/${F.gid}`);
// the roll and, at the same instant, the tab "coming back" twice: three requests for the same change
await api(mover, 'POST', `/games/${F.gid}/actions`, { type: 'roll', version: fg.version });
await watcher.page.evaluate(() => {
  document.dispatchEvent(new Event('visibilitychange'));
  document.dispatchEvent(new Event('visibilitychange'));
});
await watcher.page.locator('.layout[data-animating="true"]').waitFor({ timeout: 8000 }).catch(() => {});
await dismiss(watcher.page);
await watcher.page.waitForTimeout(1500); // anything played twice would come now
const heard = await sounds(watcher.page);
assert(heard.noise === 7, `the dice are heard once (${heard.noise / 7} times)`);
assert(heard.tone === 3, `the piece walks its 3 steps once (${heard.tone} steps heard)`);
await watcher.page.getByRole('tab', { name: 'Historial' }).click();
const rolls = await watcher.page.locator('.history').getByText(/sacó 1 y 2/).count();
assert(rolls <= 1, `the roll is in the history once (${rolls})`);
log(`${watcher.name} saw ${mover.name}'s roll once, with the live stream and the tab asking at the same time`);

// ---------------------------------------------------------------- the same game in two tabs: your turn sounds once
const twin = await watcher.page.context().newPage();
await twin.addInitScript(soundStub);
await twin.goto(`${BASE}/games/${F.gid}`);
await twin.getByRole('tab', { name: 'Historial' }).waitFor();
await dismiss(twin);
await resetSounds(watcher.page);
await resetSounds(twin);
await twin.evaluate(() => { window.__focus = false; }); // open, but behind the other one
// headless Chromium slows down a tab that is not in front: the watcher's tab goes back to the front
await watcher.page.bringToFront();
let fstate = await api(mover, 'GET', `/games/${F.gid}`);
const bought = fstate.state.pending_buy;
assert(bought, 'the roll left a street to buy');
await api(mover, 'POST', `/games/${F.gid}/actions`, { type: 'buy', version: fstate.version });
fstate = await api(mover, 'GET', `/games/${F.gid}`);
await api(mover, 'POST', `/games/${F.gid}/actions`, { type: 'end_turn', version: fstate.version });
await until(async () => (await watcher.page.getByRole('button', { name: 'Tirar los dados' }).isEnabled().catch(() => false)) &&
  (await twin.getByRole('button', { name: 'Tirar los dados' }).isEnabled().catch(() => false)), 15000);
const chimeCount = async () => (await sounds(watcher.page)).chime + (await sounds(twin)).chime;
await until(async () => (await chimeCount()) >= 1, 8000);
await watcher.page.waitForTimeout(1500); // a second one would have come by now
const chimes = await chimeCount();
const where = async (pg) => pg.evaluate(() => ({
  anim: document.querySelector('.layout')?.dataset.animating,
  roll: [...document.querySelectorAll('button')].filter((b) => /Tirar los dados/.test(b.innerText)).map((b) => !b.disabled),
  dialogs: [...document.querySelectorAll('[role=dialog]')].map((d) => (d.getAttribute('aria-label') || d.innerText).slice(0, 40)),
  last: (document.querySelector('.history')?.innerText ?? '').split('\n').slice(0, 4).join(' | '),
  vis: document.visibilityState, focus: document.hasFocus()
}));
if (chimes !== 1) console.log('  two tabs:', JSON.stringify({ current: (await api(mover, 'GET', `/games/${F.gid}`)).state.current, watcher: await where(watcher.page), twin: await where(twin) }));
assert(chimes === 1, `your turn sounds once with the game open in two tabs (${JSON.stringify([await sounds(watcher.page), await sounds(twin)])})`);
assert((await sounds(watcher.page)).chime === 1, 'and it is the tab in front that says it');
await twin.close();
log('with the game open in two tabs, «your turn» sounded once');

// ---------------------------------------------------------------- hidden in the middle of an animation: it ends at once, silently
await dismiss(watcher.page);
await api(watcher, 'POST', '/test/dice', { rolls: [[1, 3]] }); // 0 -> 4: a tax, nothing to decide
fstate = await api(watcher, 'GET', `/games/${F.gid}`);
await api(watcher, 'POST', `/games/${F.gid}/actions`, { type: 'roll', version: fstate.version });
await dismiss(watcher.page);
fstate = await api(watcher, 'GET', `/games/${F.gid}`);
await api(watcher, 'POST', `/games/${F.gid}/actions`, { type: 'end_turn', version: fstate.version });
await dismiss(watcher.page);
await api(mover, 'POST', '/test/dice', { rolls: [[3, 4]] }); // 3 -> 10: just visiting, seven steps
fstate = await api(mover, 'GET', `/games/${F.gid}`);
await resetSounds(watcher.page);
await api(mover, 'POST', `/games/${F.gid}/actions`, { type: 'roll', version: fstate.version });
await watcher.page.locator('.layout[data-animating="true"]').waitFor({ timeout: 8000 });
await watcher.page.waitForTimeout(250); // the dice are rolling
await setVisible(watcher.page, false);
const atHide = await sounds(watcher.page);
await watcher.page.locator('.layout[data-animating="false"]').waitFor({ timeout: 1500 });
await watcher.page.waitForTimeout(1500);
const afterHide = await sounds(watcher.page);
assert(afterHide.tone === atHide.tone && afterHide.noise === atHide.noise, `nothing sounds once hidden (${JSON.stringify(atHide)} -> ${JSON.stringify(afterHide)})`);
await setVisible(watcher.page, true);
await dismiss(watcher.page);
const shown = await watcher.page.evaluate(() => [...document.querySelectorAll('.board .token')].length);
assert(shown >= 2, 'the board still shows the pieces');
log('hidden in the middle of an animation, it ended at once and nothing more sounded');

// ---------------------------------------------------------------- back after a while: a summary, not a replay
await setVisible(watcher.page, false);
fstate = await api(mover, 'GET', `/games/${F.gid}`);
await api(mover, 'POST', `/games/${F.gid}/actions`, { type: 'mortgage', square: bought, version: fstate.version });
fstate = await api(mover, 'GET', `/games/${F.gid}`);
await api(mover, 'POST', `/games/${F.gid}/actions`, { type: 'end_turn', version: fstate.version });
await watcher.page.waitForTimeout(500);
await resetSounds(watcher.page);
await setVisible(watcher.page, true, 25_000); // 25 s later
const away = watcher.page.getByRole('dialog', { name: 'Mientras no estabas' });
await away.waitFor({ timeout: 8000 });
const animatedAfterAway = await watcher.page.locator('.layout[data-animating="true"]').count();
const quiet = await sounds(watcher.page);
assert(animatedAfterAway === 0 && quiet.noise === 0, `coming back shows a summary without replaying (${JSON.stringify(quiet)})`);
await away.getByRole('button').last().click().catch(() => {});
await dismiss(watcher.page);
assert(await watcher.page.getByRole('button', { name: 'Tirar los dados' }).isEnabled(), 'and then it is your turn, with its button');
log('back after a while: «Mientras no estabas» instead of replaying every move');

// ---------------------------------------------------------------- phones: notices above the bars at the bottom
await watcher.page.setViewportSize({ width: 390, height: 760 });
await watcher.page.waitForTimeout(400);
const lift = await watcher.page.evaluate(() => {
  const bar = document.querySelector('.actionbar')?.getBoundingClientRect();
  const tabs = document.querySelector('.tabs')?.getBoundingClientRect();
  const toasts = document.querySelector('.toasts')?.getBoundingClientRect();
  return { bar: bar?.top ?? null, tabs: tabs?.top ?? null, toasts: toasts?.bottom ?? null };
});
assert(lift.bar !== null && lift.toasts !== null && lift.toasts <= lift.bar + 1, `notices sit above the action bar (${JSON.stringify(lift)})`);
await watcher.page.setViewportSize({ width: 1280, height: 900 });
log('on a phone, notices appear above the action bar, not over it');

// ================================================================ moderation (#130)
// Ana reports a message of Bea's in the chat and Bea herself from Amigos; the administration
// sees both in its queue, hides the message (which resolves its report) and resolves the other.
const axeOk = async (page, include, what) => {
  // a sheet that is still sliding or fading in reads as low contrast: wait for it to settle
  await page.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running' || a.effect?.getComputedTiming().iterations === Infinity), null, { timeout: 5000 }).catch(() => {});
  await page.waitForTimeout(150);
  const r = await new AxeBuilder({ page }).include(include).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
  assert(r.violations.length === 0, `${what} passes axe: ${JSON.stringify(r.violations.map((v) => [v.id, v.nodes.map((n) => n.target)]))}`);
};
const Mod = await startGame([ana, bea]);
const ugly = `Eres un paquete y juegas fatal ${stamp}`;
await api(bea, 'POST', `/games/${Mod.gid}/messages`, { text: ugly });
await api(ana, 'POST', `/games/${Mod.gid}/messages`, { text: 'Suerte a todas' });
await open(ana, Mod.gid);
await ana.page.getByRole('tab', { name: /Chat/ }).first().click();
const uglyRow = ana.page.locator('.wall li', { hasText: ugly });
await uglyRow.waitFor();
const ownRow = ana.page.locator('.wall li', { hasText: 'Suerte a todas' });
await ownRow.waitFor();
assert(await ownRow.getByRole('button', { name: /^Denunciar/ }).count() === 0, 'your own messages cannot be reported');
// quiet until you look for it: it shows on hover or focus
await uglyRow.hover();
await uglyRow.getByRole('button', { name: 'Denunciar el mensaje de Bea' }).click();
const reportSheet = ana.page.getByRole('dialog', { name: 'Denunciar el mensaje de Bea' });
await reportSheet.waitFor();
assert(await reportSheet.getByRole('radio', { name: /^Spam/ }).evaluate((el) => el === document.activeElement), 'the report sheet starts on the first reason');
assert((await reportSheet.innerText()).includes(ugly), 'the sheet shows the message being reported');
assert(await reportSheet.getByRole('button', { name: 'Enviar denuncia' }).isDisabled(), 'nothing to send before a reason is chosen');
await axeOk(ana.page, '[role="dialog"]', 'the report sheet');
await reportSheet.getByRole('radio', { name: /^Insultos/ }).check();
await reportSheet.getByLabel('Detalles (si quieres)').fill(`Desde el principio de la partida ${stamp}`);
await reportSheet.getByRole('button', { name: 'Enviar denuncia' }).click();
await ana.page.getByText('Denuncia enviada. Gracias').first().waitFor();
await reportSheet.waitFor({ state: 'detached' });
log('a message in the chat is reported from a quiet «Denunciar» (never on your own)');

// a person, from the «…» menu in Amigos (Bea is among the people Ana played with)
await ana.page.goto(`${BASE}/friends`);
await ana.page.getByRole('button', { name: 'Más opciones: Bea' }).first().click();
await ana.page.locator('.menu:not([hidden])').getByRole('button', { name: 'Denunciar' }).click();
const personSheet = ana.page.getByRole('dialog', { name: 'Denunciar a Bea' });
await personSheet.waitFor();
assert(await personSheet.getByRole('checkbox', { name: /^Bloquear también a Bea/ }).count() === 1, 'it offers to block her too');
await personSheet.getByRole('radio', { name: /^Acoso/ }).check();
await personSheet.getByLabel('Detalles (si quieres)').fill(`Me escribe en todas las partidas ${stamp}`);
await personSheet.getByRole('button', { name: 'Enviar denuncia' }).click();
await personSheet.waitFor({ state: 'detached' });
log('a person is reported from Amigos, with «block them too» on offer');

// the administration (with two-step verification, as it must)
const dora = await newPlayer('Dora');
sql(`UPDATE users SET is_admin = 1 WHERE email = 'dora.sc.${stamp}@example.com'`);
if ((await api(dora, 'GET', '/me/2fa')).available) {
  const { secret } = await api(dora, 'POST', '/me/2fa/setup', { password: 'una frase bastante larga' });
  await api(dora, 'POST', '/me/2fa/enable', { code: totp(secret) });
}
await dora.page.goto(`${BASE}/admin?tab=reports`);
const reportsTab = dora.page.getByRole('tab', { name: /^Denuncias/ });
await reportsTab.waitFor();
const msgCard = dora.page.locator('li.report', { hasText: ugly });
const personCard = dora.page.locator('li.report', { hasText: `Me escribe en todas las partidas ${stamp}` });
await msgCard.waitFor();
await personCard.waitFor();
assert(/Denuncias\s*\d+/i.test(await reportsTab.innerText()), 'the tab says how many reports are open');
const msgText = await msgCard.innerText();
assert(msgText.includes('Insultos') && msgText.includes('Mensaje del chat') && msgText.includes(`Desde el principio de la partida ${stamp}`), `the card has the reason, the kind and the details (${msgText})`);
assert(msgText.includes('Ana') && msgText.includes('Bea'), 'and who reported whom');
assert(await msgCard.locator('blockquote', { hasText: ugly }).count() === 1, 'the message as a quote');
await axeOk(dora.page, 'main', 'the reports queue');
// hide the message: confirmed, and its report is resolved with it
await msgCard.getByRole('button', { name: 'Ocultar mensaje' }).click();
await dora.page.getByRole('alertdialog').getByRole('button', { name: 'Ocultar mensaje' }).click();
await msgCard.waitFor({ state: 'detached' });
// resolve the other one, saying what was done
await personCard.getByLabel('Qué se hizo').selectOption('warned');
await personCard.getByRole('button', { name: 'Resolver' }).click();
await dora.page.getByRole('alertdialog').getByRole('button', { name: 'Resolver' }).click();
await personCard.waitFor({ state: 'detached' });
await dora.page.getByRole('button', { name: /^Resueltas/ }).click();
await msgCard.waitFor();
await personCard.waitFor();
assert((await msgCard.innerText()).includes('Mensaje oculto'), 'the message shows as hidden, and why the report was closed');
assert(await msgCard.getByRole('button', { name: 'Mostrar mensaje' }).count() === 1, 'and it can be shown again');
assert((await personCard.innerText()).includes('Aviso a la persona'), 'the other one says what was done');
log('the administration sees both reports, hides the message and resolves the other');

// in the chat, the message is gone for everyone (Bea included), with a note that says why
await open(bea, Mod.gid);
await bea.page.getByRole('tab', { name: /Chat/ }).first().click();
await bea.page.locator('.wall').getByText('Mensaje oculto por la administración').waitFor();
assert(await bea.page.locator('.wall').getByText(ugly).count() === 0, 'its text is not shown any more');
const wall = await api(ana, 'GET', `/games/${Mod.gid}/messages`);
assert(wall.some((m) => m.hidden && m.text === null), 'the API marks it hidden, without its text');
log('a hidden message reads «Mensaje oculto por la administración» in the chat');

// ---------------------------------------------------------------- «Novedades»: what's new since your last visit, apart from what you'd read (#221)
{
  const np = watcher.page;
  const { versions } = await np.evaluate(() => fetch('/api/help/changelog').then((r) => r.json()));
  assert(versions.length >= 3, 'the changelog has a few versions');
  const fresh = versions.slice(0, 2).map((v) => v.version);
  let seenPosted = false;
  await np.route(/\/api\/me$/, async (route) => {
    if (route.request().method() !== 'GET') return route.continue();
    const r = await route.fetch(); const j = await r.json(); j.news = fresh; await route.fulfill({ response: r, json: j });
  });
  await np.route(/news-seen/, (route) => { seenPosted = true; return route.continue(); });
  await np.goto(`${BASE}/news`);
  await np.getByText('Desde tu última visita hay 2 versiones nuevas.').waitFor({ timeout: 8000 });
  assert(await np.locator('article.fresh').count() === 2, 'the two new versions are marked');
  assert(await np.locator('article.fresh .badge', { hasText: 'Nueva' }).count() === 2, 'each says «Nueva» in words');
  const older = np.locator('details.older');
  assert(!(await older.evaluate((d) => d.open)), 'what you had read is folded');
  await np.locator('details.older > summary').click();
  assert(await older.locator('article').count() === versions.length - 2, 'and opens with the rest');
  assert(await until(() => seenPosted, 5000), 'the page still counts as read');
  await np.unroute(/\/api\/me$/); await np.unroute(/news-seen/);
  log('«Novedades» marks what is new since the last visit and folds what was already read');
}

// ---------------------------------------------------------------- a turn that runs out: «Jugar en automático» goes on by itself
{
  const T = await startGame([ana, bea], 'default');
  const late = T.first;
  sql(`UPDATE games SET turn_deadline = UTC_TIMESTAMP() - INTERVAL 1 MINUTE WHERE public_id = '${T.gid}'`);
  const mine = (g) => g.participants.find((x) => x.engine_id === T.eid[late.name]);
  const after = await until(async () => { const g = await api(late, 'GET', `/games/${T.gid}`); return mine(g).autopilot ? g : null; }, 60000);
  assert(after && mine(after).autopilot_reason === 'timeout', 'the turn ran out and the bank now plays for them');
  // the games list says so at a glance
  await late.page.goto(`${BASE}/games`);
  const card = late.page.locator('a.card.game', { hasText: 'Escenario default' }).filter({ has: late.page.locator('.badge.auto') });
  await card.first().waitFor({ timeout: 8000 });
  // and the game says why, with the switch to take it back
  await open(late, T.gid);
  await late.page.getByText('Se te pasó el turno: la banca juega por ti.').waitFor({ timeout: 8000 });
  const box = late.page.getByRole('checkbox', { name: 'Jugar en automático' });
  assert(await box.isChecked(), 'the switch shows it is on');
  await box.uncheck();
  const off = await until(async () => { const g = await api(late, 'GET', `/games/${T.gid}`); return !mine(g).autopilot ? g : null; }, 8000);
  assert(off, 'taken back by hand');
  log(`${late.name}'s turn ran out: on «automático» by itself, shown in the list and in the game, and back by hand`);
}

// ---------------------------------------------------------------- another jail (#294): chosen in «Nueva partida», seen on the board, in the turn and in the history
{
  await ana.page.goto(`${BASE}/games/new`);
  await ana.page.getByLabel('Nombre de la partida').fill('Domingo en familia');
  const jails = ana.page.getByRole('group', { name: 'La cárcel de esta partida' });
  // each board comes with its own (#444, #445): grandma and the pardon in Tui-Vigo, for everyone
  const pardon = ana.page.getByRole('checkbox', { name: /^Perdón divino/ });
  const lamps = ana.page.getByRole('checkbox', { name: /^Noche de farolas/ });
  const board = (name) => ana.page.getByRole('radio', { name }).check({ force: true });
  const ticked = async () => [await pardon.isChecked(), await lamps.isChecked()].join();
  assert(await jails.getByRole('radio', { name: /^Casa de la abuela/ }).isChecked(), 'grandma, unless you say otherwise');
  assert((await ticked()) === 'true,false', 'Tui-Vigo: the pardon and no streetlights');
  await board(/^BoyBerry/);
  assert((await ticked()) === 'true,true', 'the BoyBerry: both');
  await board(/^Campus/);
  assert((await ticked()) === 'true,false' && await jails.getByRole('radio', { name: /^Revisión/ }).isChecked(), 'the USC: the exam review, and for everyone');
  await pardon.uncheck();
  await board(/^BoyBerry/);
  assert((await ticked()) === 'false,true', 'what you touched stays; the rest, as the board has it');
  await pardon.check();
  await board(/^Diócesis/);
  await jails.getByRole('radio', { name: /^Cruising/ }).check({ force: true });
  // who it is for (#23): it changes with the jail and the streetlights, and says why
  const sum = ana.page.locator('.sum');
  await sum.getByText('Subidito de tono').waitFor();
  await sum.getByText('por Cruising').waitFor();
  await jails.getByRole('radio', { name: /^Casa de la abuela/ }).check({ force: true });
  await sum.getByText('Para todo el público').waitFor();
  await lamps.check();
  await sum.getByText('por Noche de farolas').waitFor();
  await lamps.uncheck();
  await jails.getByText('¡A comer!').waitFor();
  await ana.page.getByRole('radio', { name: /^BoyBerry/ }).check({ force: true });
  await jails.waitFor({ state: 'detached' }); // the BoyBerry keeps its own
  await ana.page.getByRole('radio', { name: /^Diócesis/ }).check({ force: true });
  assert(await jails.getByRole('radio', { name: /^Casa de la abuela/ }).isChecked(), 'your jail comes back with the board');
  await ana.page.getByRole('button', { name: 'Crear partida' }).click();
  await ana.page.waitForURL(/\/games\/(?!new)[^/]+$/);
  const id = ana.page.url().split('/').pop();
  await api(bea, 'POST', `/games/${id}/join`, {});
  const g = await api(ana, 'POST', `/games/${id}/start`);
  const who = g.my_turn ? ana : bea, eid = g.state.players[g.state.current].id;
  await api(who, 'POST', `/test/games/${id}/state`, { players: { [eid]: { position: 26 } } });
  await api(who, 'POST', '/test/dice', { rolls: [[2, 2]] });
  await open(who, id);
  await act(who.page, 'Tirar los dados');
  assert(playerIn(await stateOf(who, id), eid).in_jail, 'the rules are the same');
  await who.page.getByRole('tab', { name: 'Historial' }).click();
  await who.page.locator('.history').getByText('¡Te fuiste a comer a casa de la abuela!').first().waitFor({ timeout: 10000 });
  await who.page.screenshot({ path: `${SHOTS}/scenario-jail.png` });
  assert(!/Cruising/.test(await who.page.locator('main').innerText()), 'Cruising is nowhere in this game');
  // «Ocultar lo +18»: the BoyBerry leaves «Nueva partida» and «Buscar partida», and a game of yours stays
  const night = (await api(ana, 'POST', '/games', { name: 'Noite de sábado', board_id: 'boyberry', public: true, settings: {} })).id;
  await bea.page.goto(`${BASE}/games/public`);
  await bea.page.locator('.room', { hasText: 'Noite de sábado' }).first().getByText('+18').waitFor();
  await bea.page.goto(`${BASE}/settings#p-play`);
  const hide = bea.page.getByRole('checkbox', { name: 'Ocultar lo +18' });
  await hide.check();
  await until(async () => (await api(bea, 'GET', '/me')).ui_prefs?.hide_adult, 5000);
  assert(!(await api(bea, 'GET', '/games/public')).games.some((g) => g.tone === 'adult'), 'no +18 rooms');
  await bea.page.goto(`${BASE}/games/new`);
  await bea.page.getByRole('radio', { name: /^Diócesis/ }).waitFor({ state: 'attached' });
  assert(!(await bea.page.getByRole('radio', { name: /^BoyBerry/ }).count()), 'no +18 board to choose');
  await bea.page.goto(`${BASE}/games/${night}`); // someone sends you the link: it says what it is before you join
  await bea.page.getByText('Humor de adultos: este tablero es solo para mayores de 18.').waitFor();
  await bea.page.goto(`${BASE}/settings#p-play`);
  await hide.uncheck();
  await until(async () => (await api(bea, 'GET', '/me')).ui_prefs?.hide_adult === false, 5000);
  log('who each board is for: label and reason while creating, in the rooms and before joining; and «Ocultar lo +18»');
  log('another jail: chosen in «Nueva partida» (never in the BoyBerry), and grandma everywhere instead of Cruising');
}

// ---------------------------------------------------------------- the BoyBerry (#251): tokens of its own, cards with two phrases and three doors
{
  const { id } = await api(ana, 'POST', '/games', { name: 'Noche en el BoyBerry', board_id: 'boyberry', settings: { rules: { streetlights: true, streetlights_anytime: true } } });
  let g = await api(bea, 'POST', `/games/${id}/join`, {});
  const beas = g.participants.find((x) => x.is_me).piece;
  await ana.page.goto(`${BASE}/games/${id}`);
  const worn = () => ana.page.evaluate(() => { const { skin, look, mode } = document.documentElement.dataset; return `${skin} ${look} ${mode}`; });
  const swap = ana.page.getByRole('button', { name: /^Cambiar ficha/ });
  await swap.click();
  assert(await worn() === 'tradicional boyberry dark', `the whole page has the colours of the board and the shapes of her theme (${await worn()})`);
  const sheet = ana.page.getByRole('dialog', { name: 'Elige tu ficha' });
  await sheet.waitFor();
  assert(await sheet.locator('.pieces button').count() === 11, 'the eleven tokens of the board');
  assert(await sheet.locator('.pieces button:disabled').count() === 1, "someone else's token cannot be taken");
  const want = beas === 'fan' ? ['Tacón', 'heel'] : ['Abanico', 'fan'];
  await sheet.getByRole('button', { name: new RegExp(`^${want[0]}`) }).click();
  await sheet.waitFor({ state: 'hidden' });
  await ana.page.getByText(`Tu ficha: ${want[0]}`).waitFor();
  g = await api(ana, 'POST', `/games/${id}/start`);
  assert(g.participants.find((x) => x.is_me).piece === want[1], 'the token chosen is the one in the game');
  const turn = g.my_turn ? ana : bea;
  await open(turn, id);
  await turn.page.getByRole('img', { name: 'BoyBerry' }).waitFor(); // the neon sign in the middle
  // three doors instead of three streetlights
  await turn.page.getByRole('button', { name: 'Bajar al cuarto oscuro' }).click();
  await turn.page.getByRole('alertdialog').getByRole('button', { name: 'Bajar', exact: true }).click();
  await turn.page.getByRole('button', { name: 'Puerta 2' }).click();
  await turn.page.getByRole('dialog').waitFor();
  assert(!/farola|paliza|cliente/i.test(await turn.page.getByRole('dialog').innerText()), 'what was behind the door, in the words of the board');
  await dismiss(turn.page);
  // a card: which of its two phrases it says goes by the number of the play, the same for everyone and in the history
  await api(turn, 'POST', '/test/dice', { rolls: [[3, 4]] });
  await api(turn, 'POST', `/games/${id}/actions`, { type: 'roll', version: (await api(turn, 'GET', `/games/${id}`)).version });
  const drawn = (await api(turn, 'GET', `/games/${id}/events`)).find((e) => e.kind === 'card_drawn');
  const { board } = await api(turn, 'GET', `/games/${id}`);
  const card = board.decks[drawn.data.deck].cards.find((c) => c.id === drawn.data.card);
  await dismiss(turn.page);
  await turn.page.getByRole('tab', { name: 'Historial' }).click();
  // the history quotes the card, so the quotes inside it are “these” (innerQuotes in lib/events.ts)
  const said = (drawn.seq % 2 ? card.alt : card.text).es.replaceAll('«', '“').replaceAll('»', '”');
  await turn.page.getByText(said.slice(0, 30)).first().waitFor({ timeout: 10000 });
  await turn.page.screenshot({ path: `${SHOTS}/scenario-boyberry.png` });
  // out of the game, your own theme again, without going through the server
  await open(ana, id); // closes «Mientras no estabas», which shows when Bea was the one playing
  await ana.page.getByRole('img', { name: 'BoyBerry' }).waitFor();
  await ana.page.getByRole('link', { name: 'Partidas' }).first().click();
  await ana.page.waitForFunction(() => !document.documentElement.dataset.look && document.documentElement.dataset.skin === 'tradicional', null, { timeout: 5000 });
  log('the BoyBerry: its colours on your theme while the game is open, a token of its own, the neon sign, three doors and a card with two phrases');
}

// ---------------------------------------------------------------- bots (#250): the worker plays them at once, and they trade
{
  const { id } = await api(ana, 'POST', '/games', { name: 'Con un bot' });
  let g = await api(ana, 'POST', `/games/${id}/bots`);
  const bot = g.participants.find((x) => x.is_bot);
  assert(bot && !bot.is_me && !bot.username, 'a bot sits at the table, with no account');
  g = await api(ana, 'POST', `/games/${id}/start`);
  if (g.current_participant_id !== bot.id) { // Ana starts: a quick turn, to the tax
    await api(ana, 'POST', '/test/dice', { rolls: [[1, 3]] });
    g = (await api(ana, 'POST', `/games/${id}/actions`, { type: 'roll', version: g.version })).game;
    await api(ana, 'POST', `/games/${id}/actions`, { type: 'end_turn', version: g.version });
  }
  // the worker plays the bot's whole turn within a few seconds, and it is Ana's turn again
  const back = await until(async () => { const x = await api(ana, 'GET', `/games/${id}`); return x.my_turn && x.turn_number > 1 ? x : null; }, 30000);
  assert(back, 'the bot played its turn by itself');
  const events = await api(ana, 'GET', `/games/${id}/events`);
  assert(events.some((e) => e.player === bot.engine_id && e.kind === 'dice_rolled'), 'the bot rolled the dice');
  assert(!events.some((e) => e.player === bot.engine_id && e.kind === 'turn_timed_out'), 'a bot plays: its time never runs out');
  // in the game, its mark in words and with an icon
  await open(ana, id);
  await ana.page.locator('.players .badge', { hasText: 'bot' }).first().waitFor();
  await ana.page.screenshot({ path: `${SHOTS}/scenario-bot.png`, fullPage: true });
  // trades: it answers at once. Money for nothing better is a no; too little for its street is a counter-offer
  const offer = await api(ana, 'POST', `/games/${id}/trades`, { to: bot.id, give: { cash: 10 }, receive: { cash: 10 } });
  assert(offer.status === 'rejected' && offer.reason === 'bot', 'a bot says no at once to what it does not want');
  const street = back.board.squares.filter((s) => s.type === 'street').at(-1);
  await api(ana, 'POST', `/test/games/${id}/state`, { properties: { [street.id]: { owner: bot.engine_id } } });
  await open(ana, id);
  await ana.page.getByRole('tab', { name: /Tratos/ }).first().click();
  const asked = await api(ana, 'POST', `/games/${id}/trades`, { to: bot.id, give: { cash: 10 }, receive: { squares: [street.id] } });
  assert(asked.status === 'countered', 'a bot asks for more money for its street');
  const counter = (await api(ana, 'GET', `/games/${id}/trades`)).find((o) => o.incoming && o.status === 'pending');
  assert(counter.receive.cash > street.price && counter.give.squares[0] === street.id, 'it wants more than the price');
  await ana.page.getByRole('button', { name: 'Aceptar' }).first().click();
  await ana.page.getByRole('alertdialog').getByRole('button', { name: 'Aceptar' }).click();
  const mine = await until(async () => { const x = await api(ana, 'GET', `/games/${id}`); return x.state.properties[street.id].owner === back.participants.find((p) => p.is_me).engine_id; }, 8000);
  assert(mine, 'accepting the counter-offer closes the trade');
  const paid = await api(ana, 'POST', `/games/${id}/trades`, { to: bot.id, give: { squares: [street.id] }, receive: { cash: 50 } });
  assert(paid.status === 'accepted', 'a bot accepts a good deal at once');
  log(`a game with ${bot.name} (bot): the worker played its turn, it shows its mark, and it answers trades: no, a counter-offer, yes`);
}

// ---------------------------------------------------------------- the practice game (v3): from Inicio to the end card
{
  const pau = await newPlayer('Pau');
  const p = pau.page;
  await p.getByRole('button', { name: 'Jugar una de práctica' }).click();
  await p.waitForURL(/\/games\/(?!new)[^/]+$/);
  const id = p.url().split('/').pop();
  const tip = p.locator('.tip');
  // the bots may have gone first: their turns came with the game, so it is already Pau's
  await tip.getByRole('heading', { name: 'Te toca tirar' }).waitFor({ timeout: 15000 });
  await p.screenshot({ path: `${SHOTS}/scenario-practice.png` });
  let g = await api(pau, 'GET', `/games/${id}`);
  assert(g.practice && g.my_turn && g.turn_deadline === null && g.participants.filter((x) => x.is_bot).length === 2, 'two bots, my turn and no clock');
  await tip.getByRole('button', { name: 'Entendido' }).click();
  await tip.getByRole('heading', { name: 'Te toca tirar' }).waitFor({ state: 'detached' });
  await p.reload();
  await p.getByRole('button', { name: 'Tirar los dados' }).first().waitFor();
  assert(!(await tip.getByRole('heading', { name: 'Te toca tirar' }).count()), 'advice already read does not come back');
  // the moves below go through the API, so the screen may sum them up at any moment: close it, as anyone would
  const away = p.getByRole('dialog').filter({ hasText: 'Mientras no estabas' });
  await p.addLocatorHandler(away, () => away.getByRole('button', { name: 'Entendido' }).click());
  // the bots play inside the move: no waiting for the worker
  while ((g = await api(pau, 'GET', `/games/${id}`)).turn_number < 4) {
    const type = ['roll', 'decline', 'auto_liquidate', 'end_turn'].find((x) => g.allowed_actions.includes(x));
    g = (await api(pau, 'POST', `/games/${id}/actions`, { type, version: g.version })).game;
    assert(g.my_turn, 'the bots answer at once');
  }
  // one is enough at a time, and it can be left without a trace
  await open(pau, id);
  await p.getByRole('button', { name: 'Dejar la práctica' }).click();
  await p.getByRole('alertdialog').getByRole('button', { name: 'Dejar la práctica' }).click();
  await p.waitForURL(new RegExp(`${BASE}/?$`));
  assert((await api(pau, 'GET', '/games')).length === 0, 'nothing is left of it');
  await p.getByRole('button', { name: 'Jugar una de práctica' }).waitFor();
  log('the practice game: advice read once, bots that answer at once, no clock, and it leaves nothing behind');
}

// from here on Bea opens the games: each account can create twenty a day
// ---------------------------------------------------------------- the BoyBerry's secrets: Trakatrá on the way out of Cruising, half a rent with a drink, and choosing who to pray to
{
  const G = await startGame([bea, ana], 'boyberry', { rules: { divine_pardon: true, prayer_at_once_for_two: false } });
  const who = G.second, other = G.first, me = G.eid[who.name], them = G.eid[other.name], page = who.page;
  const tags = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
  const send = async (p, type) => api(p, 'POST', `/games/${G.gid}/actions`, { type, version: (await api(p, 'GET', `/games/${G.gid}`)).version });
  const street = 's08';
  await api(who, 'POST', `/test/games/${G.gid}/state`, { players: { [me]: { cash: 1000, position: 10, in_jail: true } }, properties: { [street]: { owner: them } } });
  await api(who, 'POST', '/test/encounter', { tip: 200, drink: true });
  await api(who, 'POST', '/test/dice', { rolls: [[4, 6], [2, 2], [1, 3]] }); // to Cruising, just looking; out with doubles, to a street of the first one; and the way in
  await send(other, 'roll');
  await send(other, 'end_turn');
  await open(who, G.gid);
  await page.getByRole('button', { name: 'Tirar los dados' }).click(); // not act(): it closes whatever shows
  const meet = page.getByRole('dialog', { name: '¡Trakatrá!' });
  await meet.waitFor({ timeout: 15000 });
  assert(/200 ptas y un cubata/.test(await meet.innerText()), 'what you come back with');
  const axeMeet = await new AxeBuilder({ page }).include('[role="dialog"]').withTags(tags).analyze();
  assert(!axeMeet.violations.length, `the encounter passes axe: ${axeMeet.violations.map((v) => v.id).join(', ')}`);
  await page.screenshot({ path: `${SHOTS}/scenario-encounter.png` });
  await meet.getByRole('button', { name: 'Volver a la barra' }).click();
  await meet.waitFor({ state: 'hidden' });
  const after = await stateOf(who, G.gid);
  assert(playerIn(after, me).cash === 1194, `the tip, and half the rent of 12: ${playerIn(after, me).cash}`);
  assert(!after.drinks.length, 'one drink, one rent');
  await page.getByRole('tab', { name: 'Historial' }).click();
  await page.getByText(/Vas con el puntito, regateas y pagas solo la mitad/).first().waitFor({ timeout: 10000 });
  assert(!JSON.stringify((await api(who, 'GET', `/games/${G.gid}`)).board).includes('one_in'), 'how often it happens is a secret');
  log('out of Cruising into Trakatrá: a tip, a drink, and half the next rent');
  // the other one cannot pay the way in, and prays: to Bad Gyal unless they choose somebody else
  await send(who, 'end_turn').catch(() => {});
  await api(who, 'POST', `/test/games/${G.gid}/state`, { players: { [them]: { cash: 10, position: 0 } }, properties: { [street]: { owner: null } } });
  await send(other, 'roll');
  await open(other, G.gid);
  const confession = other.page.getByRole('region', { name: 'Perdón divino' });
  await confession.waitFor({ timeout: 15000 });
  const idols = confession.getByRole('group', { name: '¿A quién le rezas?' });
  assert(await idols.getByRole('radio').count() === 3, 'three idols to choose from');
  assert(await idols.getByRole('radio', { name: 'Bad Gyal' }).isChecked(), 'Bad Gyal unless you choose somebody else');
  const axeIdols = await new AxeBuilder({ page: other.page }).include('.pray').withTags(tags).analyze();
  assert(!axeIdols.violations.length, `choosing passes axe: ${axeIdols.violations.map((v) => v.id).join(', ')}`);
  await other.page.screenshot({ path: `${SHOTS}/scenario-idol-choose.png` });
  await idols.getByText('Lady Gaga').click();
  await confession.getByRole('button', { name: 'Confesarme' }).click();
  await confession.getByRole('button', { name: 'Elegir a otra' }).click(); // you can think again
  assert(await idols.getByRole('radio', { name: 'Lady Gaga' }).isChecked(), 'and what you chose is still there');
  await idols.getByText('Ariana Grande').click();
  await confession.getByRole('button', { name: 'Confesarme' }).click();
  for (let n = 0; n < 3; n++) await confession.locator('button.option').first().click();
  await confession.getByRole('button', { name: 'Rezar a Ariana Grande', exact: true }).click();
  assert(await until(async () => (await stateOf(other, G.gid)).prayer?.status === 'praying', 10000), 'praying');
  assert((await api(other, 'GET', '/me')).ui_prefs.idol === 'ariana', 'the last one chosen is remembered in the account');
  await open(who, G.gid);
  await page.getByText(`${other.name} le está rezando a Ariana Grande`).first().waitFor({ timeout: 15000 });
  await page.screenshot({ path: `${SHOTS}/scenario-idol-others.png` });
  await api(other, 'POST', `/test/games/${G.gid}/prayer`, { heard: true });
  const heard = other.page.getByRole('dialog', { name: 'Ariana Grande te ha escuchado' });
  await heard.waitFor({ timeout: 15000 });
  assert(/«.*“.+”.*»/.test(await heard.innerText()), 'and she says something of hers');
  const axeHeard = await new AxeBuilder({ page: other.page }).include('[role="dialog"]').withTags(tags).analyze();
  assert(!axeHeard.violations.length, `her answer passes axe: ${axeHeard.violations.map((v) => v.id).join(', ')}`);
  await other.page.screenshot({ path: `${SHOTS}/scenario-idol-heard.png` });
  await heard.getByRole('button', { name: 'Amén, reina' }).click();
  await heard.waitFor({ state: 'hidden' });
  await other.page.getByRole('tab', { name: 'Historial' }).click();
  const told = other.page.locator('.history li', { hasText: 'Ariana Grande te ha escuchado' });
  await told.first().waitFor({ timeout: 10000 });
  assert(await told.first().locator('.ev-icon use[href$="#i-ariana"]').count() === 1, 'and the history draws who it was');
  log('choosing who to pray to: Ariana Grande, and she listens');
}

// ---------------------------------------------------------------- the space bar rolls the dice, but not while you write
{
  const K = await startGame([bea, ana]), who = K.first, page = who.page, was = page.viewportSize(), turn = async () => (await api(who, 'GET', `/games/${K.gid}`)).state.phase;
  await page.setViewportSize({ width: 1280, height: 800 });
  await api(who, 'POST', '/test/dice', { rolls: [[1, 2]] });
  await open(who, K.gid);
  await page.getByRole('button', { name: 'Tirar los dados' }).first().waitFor();
  await page.getByRole('tab', { name: 'Chat' }).click();
  await page.locator('#wall-text').fill('hola');
  await page.keyboard.press('Space');
  assert((await page.locator('#wall-text').inputValue()) === 'hola ', 'in the chat, space writes a space');
  await page.locator('#wall-text').fill('');
  await page.locator('h1').first().click();
  await page.keyboard.press('Space');
  await page.waitForTimeout(600);
  assert((await turn()) === 'awaiting_roll', 'with the chat open it does not roll, even if you are not writing yet');
  await page.getByRole('tab', { name: 'Propiedades' }).click();
  await page.getByRole('tab', { name: 'Propiedades' }).evaluate((e) => e.blur());
  await page.keyboard.press('Tab');
  await page.keyboard.press('Space');
  await page.waitForTimeout(600);
  assert((await turn()) === 'awaiting_roll', 'a button reached with the keyboard keeps its space');
  await page.keyboard.press('Escape');
  await open(who, K.gid);
  await page.getByRole('tab', { name: 'Propiedades' }).click();
  await page.keyboard.press('Space');
  await page.getByRole('button', { name: /^Comprar/ }).first().waitFor({ timeout: 10000 });
  await page.setViewportSize(was);
  log('the space bar rolls the dice, not in the chat nor while you write');
}

// ---------------------------------------------------------------- a card closes with the keyboard, once it has turned over (#446)
for (const key of ['Space', 'Enter', 'Escape']) {
  const C = await startGame([bea, ana]), who = C.first, page = who.page;
  await api(who, 'POST', `/test/games/${C.gid}/state`, { players: { [C.eid[who.name]]: { position: 4 } } });
  await api(who, 'POST', '/test/dice', { rolls: [[1, 2]] }); // 4 -> 7: Suerte
  await open(who, C.gid);
  await page.getByRole('button', { name: 'Tirar los dados' }).first().click();
  const card = page.getByRole('dialog', { name: 'Suerte' });
  await card.waitFor({ timeout: 10000 });
  await page.keyboard.press(key);
  await page.waitForTimeout(200);
  assert(await card.isVisible(), `${key} does not close a card still face down`);
  const ok = card.getByRole('button', { name: 'Vale' });
  assert(await until(() => ok.evaluate((e) => e === document.activeElement), 5000), 'face up, its button has the focus');
  await page.keyboard.press('Tab');
  assert(await ok.evaluate((e) => e === document.activeElement), 'Tab stays in the card');
  await page.keyboard.press(key);
  await card.waitFor({ state: 'hidden', timeout: 3000 });
  await dismiss(page);
}
log('a card closes with space, Enter or Escape, but not before it can be read');

// ---------------------------------------------------------------- a whole turn with the keyboard (#446)
{
  const K = await startGame([bea, ana]), who = K.first, page = who.page, me = K.eid[who.name];
  const press = async (key) => { await page.waitForTimeout(600); await page.keyboard.press(key); };
  const button = (name) => page.locator('.actions, .debt, .auction').getByRole('button', { name });
  await page.setViewportSize({ width: 1280, height: 900 });
  await api(who, 'POST', '/test/dice', { rolls: [[1, 2]] }); // 0 -> 3: a street
  await open(who, K.gid);
  await press('Space');
  await page.keyboard.press('1'); // too soon: the street is not even on the screen
  await button(/^Comprar/).waitFor({ timeout: 10000 });
  assert(await page.locator('.actions kbd').first().isVisible(), 'the buttons say their key');
  const axeKeys = await new AxeBuilder({ page }).include('.actions').withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
  assert(axeKeys.violations.length === 0, `the keys on the buttons: ${axeKeys.violations.map((v) => v.id)}`);
  await page.screenshot({ path: `${SHOTS}/keys-buy.png` });
  await press('2');
  const bid = page.locator('.auction input');
  await bid.waitFor({ timeout: 10000 });
  assert(await until(() => bid.evaluate((e) => e === document.activeElement), 5000), 'sent to auction with the keyboard, its bid opens with the focus in the field');
  assert(await page.locator('[aria-keyshortcuts="Enter"]').count() === 1, 'while you bid, Enter is only for the bid');
  const before = Number(await bid.inputValue());
  await press('ArrowUp');
  assert(Number(await bid.inputValue()) === before + 10, 'the arrows change the bid');
  await page.screenshot({ path: `${SHOTS}/keys-bid.png` });
  await page.keyboard.press('Enter');
  await page.keyboard.press('Enter'); // twice without meaning to: the turn does not end
  await bid.waitFor({ state: 'hidden', timeout: 10000 });
  await page.waitForTimeout(300);
  assert((await api(who, 'GET', `/games/${K.gid}`)).my_turn, 'Enter twice bids, and does not end the turn');
  await press('Enter');
  assert(await until(async () => !(await api(who, 'GET', `/games/${K.gid}`)).my_turn, 8000), 'Enter ends the turn');

  // a debt: B asks the bank, Escape goes back, Y is «Lo hago yo», a number mortgages
  const D = await startGame([bea, ana]), owes = D.first, dp = owes.page, id = D.eid[owes.name];
  const state = async () => (await api(owes, 'GET', `/games/${D.gid}`)).state;
  const hit = async (key) => { await dp.waitForTimeout(600); await dp.keyboard.press(key); };
  await dp.setViewportSize({ width: 1280, height: 900 });
  await api(owes, 'POST', `/test/games/${D.gid}/state`, { players: { [id]: { cash: 10 } }, properties: { s20: { owner: id }, s21: { owner: id } } });
  await api(owes, 'POST', '/test/dice', { rolls: [[1, 3]] }); // 0 -> 4: the tax of 200
  await open(owes, D.gid);
  await hit('Space');
  await dp.getByRole('heading', { name: 'Te toca pagar' }).waitFor({ timeout: 10000 });
  await hit('b');
  const sure = dp.getByRole('alertdialog');
  await sure.waitFor({ timeout: 5000 });
  await dp.screenshot({ path: `${SHOTS}/keys-debt-bank.png` });
  await hit('Escape');
  await sure.waitFor({ state: 'hidden' });
  assert((await state()).debt, 'Escape goes back and nothing is sold');
  await hit('y');
  await dp.getByRole('tab', { name: 'Lo hago yo', selected: true }).waitFor();
  await dp.waitForTimeout(300);
  await dp.screenshot({ path: `${SHOTS}/keys-debt-me.png` });
  await hit('1');
  await sure.waitFor({ timeout: 5000 });
  await hit('Enter');
  assert(await until(async () => Object.values((await state()).properties).some((p) => p.mortgaged), 8000), 'a number and Enter mortgage');
  await hit('b');
  await dp.getByRole('tab', { name: 'Que lo haga el banco', selected: true }).waitFor();
  await hit('b');
  await sure.waitFor({ timeout: 5000 });
  await hit('Enter');
  assert(await until(async () => !(await state()).debt, 8000), 'B and Enter leave it to the bank');

  // turned off in Ajustes, they are neither drawn nor pressed
  await dp.goto(`${BASE}/settings#p-play`);
  await dp.getByRole('checkbox', { name: 'Jugar con el teclado' }).uncheck();
  await open(owes, D.gid);
  assert(!(await dp.locator('.actions kbd').count()), 'turned off, no button says its key');
  await hit('Enter');
  await dp.waitForTimeout(600);
  assert((await api(owes, 'GET', `/games/${D.gid}`)).my_turn, 'turned off, Enter does not end the turn');
  await dp.goto(`${BASE}/settings#p-play`);
  await dp.getByRole('checkbox', { name: 'Jugar con el teclado' }).check();
  await dp.waitForTimeout(500);
  log('a whole turn with the keyboard: roll, auction, bid, end; a debt with the bank or by yourself; and turned off');
}

// ---------------------------------------------------------------- the chat: each message once and in order, whatever arrives first
{
  const W = await startGame([ana, bea]), page = ana.page, list = page.locator('.wall ol li .text');
  const broken = [], hear = (e) => broken.push(e.message);
  const texts = async () => (await list.allTextContents()).join(' | ');
  const url = new RegExp(`/api/games/${W.gid}/messages(\\?.*)?$`);
  page.on('pageerror', hear);
  await api(bea, 'POST', `/games/${W.gid}/messages`, { text: 'primero' });
  await open(ana, W.gid);
  await page.getByRole('tab', { name: 'Chat' }).click();
  await list.getByText('primero').waitFor();
  // yours comes back with the list, reloaded because of it, before the answer to having sent it
  let reloaded;
  const seen = new Promise((r) => { reloaded = r; });
  await page.route(url, async (route) => {
    const res = await route.fetch();
    if (route.request().method() === 'POST') await Promise.race([seen, new Promise((r) => setTimeout(r, 6000))]);
    await route.fulfill({ response: res });
    if (route.request().method() === 'GET' && (await res.text()).includes('segundo')) setTimeout(reloaded, 300);
  });
  await page.locator('#wall-text').fill('segundo');
  await page.locator('.wall button.send').click();
  await until(async () => (await page.locator('#wall-text').inputValue()) === '', 9000);
  await page.waitForTimeout(500);
  assert((await texts()) === 'primero | segundo' && !broken.length, `a message sent while the chat reloads is there once: ${await texts()} ${broken.join(' ')}`);
  await page.unroute(url);
  // a slow reload that arrives after a newer one does not take the last messages away
  let held = 0, free;
  const later = new Promise((r) => { free = r; });
  await page.route(url, async (route) => {
    if (route.request().method() !== 'GET') return route.continue();
    const first = !held++;
    const res = await route.fetch();
    if (first) await later;
    await route.fulfill({ response: res });
  });
  await api(bea, 'POST', `/games/${W.gid}/messages`, { text: 'tercero' });
  assert(await until(() => held, 8000), 'the chat reloads with a new message');
  await api(bea, 'POST', `/games/${W.gid}/messages`, { text: 'cuarto' });
  await list.getByText('cuarto').waitFor({ timeout: 8000 });
  free();
  await page.waitForTimeout(800);
  assert((await texts()) === 'primero | segundo | tercero | cuarto' && !broken.length, `an old reload does not undo a newer one: ${await texts()} ${broken.join(' ')}`);
  await page.unroute(url);
  page.off('pageerror', hear);
  log('the chat shows each message once and in order, whatever arrives first');
}

// ---------------------------------------------------------------- «Terminar el turno solo», after the dice or after anything else; and «Libres»
{
  const prefs = async (on) => { for (const p of [ana, bea]) await api(p, 'PATCH', '/me', { ui_prefs: { ...(await api(p, 'GET', '/me')).ui_prefs, auto_end: on } }); };
  await prefs(true);
  const E = await startGame([bea, ana]), who = E.first, page = who.page, mine = async () => (await api(who, 'GET', `/games/${E.gid}`)).my_turn;
  await api(who, 'POST', '/test/dice', { rolls: [[1, 2], [1, 3], [2, 3]] });
  await open(who, E.gid);
  await act(page, 'Tirar los dados');
  await page.getByRole('button', { name: /^Comprar/ }).first().waitFor();
  await page.waitForTimeout(4000);
  assert(await mine(), 'with something on offer the turn waits for you');
  await page.getByRole('button', { name: /^Comprar/ }).first().click();
  assert(await until(async () => !(await mine()), 12000), 'bought: nothing left to decide, and the turn ends by itself');
  log('the turn ends by itself after buying too');
  // stopped by hand, it stays stopped, also after opening the game again
  await api(E.second, 'POST', `/games/${E.gid}/actions`, { type: 'roll', version: (await api(E.second, 'GET', `/games/${E.gid}`)).version });
  await api(E.second, 'POST', `/games/${E.gid}/actions`, { type: 'end_turn', version: (await api(E.second, 'GET', `/games/${E.gid}`)).version }).catch(() => {});
  assert(await until(mine, 8000), 'their turn again');
  await api(who, 'POST', `/test/games/${E.gid}/state`, { players: { [E.eid[who.name]]: { position: 5 } } }); // 5 + 5: Cruising, just visiting
  await open(who, E.gid);
  await act(page, 'Tirar los dados');
  await page.locator('.auto-end').getByRole('button', { name: 'Cancelar' }).click({ timeout: 12000 });
  await open(who, E.gid);
  await page.waitForTimeout(4500);
  assert(await mine(), 'stopped by hand, the turn is yours to end');
  log('stopping the countdown lasts the whole turn');
  await prefs(false);
  // every property with an owner: «Libres» has nothing to say
  await page.getByRole('tab', { name: 'Propiedades' }).click();
  await page.getByRole('radio', { name: /^Libres/ }).waitFor();
  const all = Object.keys((await api(who, 'GET', `/games/${E.gid}`)).state.properties);
  await api(who, 'POST', `/test/games/${E.gid}/state`, { properties: Object.fromEntries(all.map((s, i) => [s, { owner: E.eid[i % 2 ? who.name : E.second.name] }])) });
  await open(who, E.gid);
  await page.getByRole('tab', { name: 'Propiedades' }).click();
  await page.getByRole('radio', { name: /^Mías|^Tuyas|^Mis/ }).waitFor();
  assert((await page.getByRole('radio', { name: /^Libres/ }).count()) === 0, 'no filter for free properties when none is left');
  log('«Libres» goes away when everything has an owner');
}

} // second half

await browser.close();
console.log('ALL SCENARIOS GOOD');
