// Responsive layout check: every main screen at many widths, from a small phone to a wide desktop,
// including a desktop browser on half the screen. For each one: no sideways scroll, every button,
// tab and field fully on screen, not cut by its container, its text fits, and no two of them overlap.
//   PTASPOLY_TEST_MODE=true docker compose up -d && node e2e/layout.mjs
// Fails listing every problem; pictures of the screens with problems go to $SHOTS_DIR.
// LAYOUT_SIZES=phone-375,desktop-1280 limits the sizes; LAYOUT_SHOTS=1 saves every screen, LAYOUT_DARK=1 in dark mode.
// The sizes run side by side (LAYOUT_CONCURRENCY, 3 by default): every visit only reads.
import { execSync } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { totp } from './totp.mjs';
import AxeBuilder from '@axe-core/playwright';
import { chromium, devices } from 'playwright';

const BASE = process.env.BASE_URL ?? 'http://localhost:8080';
const API = `${new URL(BASE).pathname.replace(/\/$/, '')}/api`;
const SHOTS = process.env.SHOTS_DIR ?? 'e2e/screenshots';
mkdirSync(SHOTS, { recursive: true });
const sh = (cmd) => execSync(cmd, { encoding: 'utf8' });
const invite = () => sh('docker compose exec -T backend python -m ptaspoly_api.cli create-invite').match(/Code: (\S+)/)[1];
const sql = (q) => sh(`docker compose exec -T mariadb mariadb -uptaspoly -p"$\{MARIADB_PASSWORD:-ptaspoly-dev-password\}" ptaspoly -N -e "${q}"`);
const stamp = Date.now();
const PASSWORD = 'una frase bastante larga';

/** [name, width, height]: phones, tablets, a desktop window on half a screen and full desktops */
const SIZES = [
  ['phone-320', 320, 640], ['phone-375', 375, 740], ['phone-414', 414, 860],
  ['tablet-600', 600, 900], ['tablet-768', 768, 1024],
  ['half-720', 720, 900], ['half-960', 960, 1000], ['laptop-1024', 1024, 768],
  ['desktop-1280', 1280, 800], ['desktop-1440', 1440, 900], ['desktop-1920', 1920, 1080]
];
const ONLY = process.env.LAYOUT_SIZES?.split(',');
// LAYOUT_PART=1/4: one of several computers sharing the work (.github/workflows/ci.yml): each size is cut in halves
// and they are dealt out, so no computer gets all the slow ones
const [PART, PARTS] = (process.env.LAYOUT_PART ?? '1/1').split('/').map(Number);
/** LAYOUT_SCREENS=crear-cuenta,entrar: only those, while working on them */
const ONLY_SCREENS = process.env.LAYOUT_SCREENS?.split(',');

sql('DELETE FROM rate_limit_hits');
const browser = await chromium.launch();
// Playwright hides the scrollbars: at the sizes of a computer they are shown, as they take room and have rules of their own (bars)
const barred = await chromium.launch({ ignoreDefaultArgs: ['--hide-scrollbars'] });
const WITH_BARS = /^(half|laptop|desktop)-/;

async function register(name) {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, locale: 'es-ES' });
  const page = await ctx.newPage();
  await page.goto(`${BASE}/invite/${invite()}`);
  await page.getByLabel('Nombre visible').fill(name);
  await page.getByLabel('Correo electrónico').fill(`${name.toLowerCase().normalize('NFD').replace(/[^a-z]/g, '')}.layout.${stamp}@example.com`);
  await page.getByLabel('Contraseña').fill(PASSWORD);
  await page.getByRole('radio', { name: /En femenino/ }).check();
  for (const box of await page.getByRole('checkbox').all()) await box.check(); // terms and 18+
  await page.getByRole('button', { name: 'Crear cuenta' }).click();
  await page.waitForURL(/\/welcome/);
  await page.locator('.practice').getByRole('button', { name: 'Ahora no' }).click();
  await page.waitForURL(new RegExp(`${BASE}/?$`));
  return { name, ctx, page };
}

async function api(page, method, path, body) {
  const res = await page.evaluate(async ([url, method, body]) => {
    const r = await fetch(url, { method, credentials: 'same-origin', headers: { 'X-Requested-With': 'ptaspoly', ...(body ? { 'Content-Type': 'application/json' } : {}) }, body: body ? JSON.stringify(body) : undefined });
    const text = await r.text();
    return { status: r.status, body: text ? JSON.parse(text) : null };
  }, [`${API}${path}`, method, body ?? null]);
  if (res.status >= 300) throw new Error(`${method} ${path} -> ${res.status} ${JSON.stringify(res.body)}`);
  return res.body;
}

// ------------------------------------------------------------------ data: a game in full swing
const ana = await register('Ana');
// Ana also looks after the platform: the admin panel's games and a game as a spectator (#116)
sql(`UPDATE users SET is_admin = 1 WHERE email = 'ana.layout.${stamp}@example.com'`);
// with two-step verification on, as an administrator must (#129)
{
  const { available } = await api(ana.page, 'GET', '/me/2fa');
  if (available) {
    const { secret } = await api(ana.page, 'POST', '/me/2fa/setup', { password: PASSWORD });
    await api(ana.page, 'POST', '/me/2fa/enable', { code: totp(secret) });
  }
}
const bea = await register('Bea');
// somebody without an account, for the public screens (#27)
const guest = { name: 'guest', ctx: await browser.newContext({ viewport: { width: 1280, height: 900 }, locale: 'es-ES' }) };
// two people waiting on the waiting list, with long names and addresses (#27)
sql(`INSERT INTO access_requests (email, display_name, locale, status, created_at, confirmed_at, mail_attempts) VALUES ('maria.del.carmen.fernandez.${stamp}@un-dominio-bastante-largo.example.com', 'María del Carmen Fernández', 'es', 'pending', UTC_TIMESTAMP(), UTC_TIMESTAMP(), 0), ('xoan.${stamp}@example.com', 'Xoán', 'gl', 'pending', UTC_TIMESTAMP(), UTC_TIMESTAMP(), 0)`);
const { id: gid } = await api(ana.page, 'POST', '/games', { name: 'Partida de los domingos con nombre largo', board_id: 'default' });
await api(bea.page, 'POST', `/games/${gid}/join`, {});
const game = await api(ana.page, 'POST', `/games/${gid}/start`);
const eid = Object.fromEntries(game.participants.map((x) => [x.name, x.engine_id]));
const me = game.participants.find((x) => x.id === game.current_participant_id).name === 'Ana' ? ana : bea;
const them = me === ana ? bea : ana;
await api(me.page, 'POST', `/test/games/${gid}/state`, {
  properties: { s01: { owner: eid[me.name], level: 2 }, s02: { owner: eid[me.name], level: 1 }, s06: { owner: eid[them.name] }, s11: { owner: eid[them.name], mortgaged: true },
    s13: { owner: eid[me.name], mortgaged: true }, s14: { owner: eid[me.name] } }
});
await api(them.page, 'POST', `/games/${gid}/messages`, { text: 'Hola, ¿alguien me vende una calle? Pago bien, de verdad, palabra.' });
// two tracks on a board, one with a long name and quiet (silent MP3 frames)
for (const [title, active, moment] of [['Unha canción cun nome tan longo que non colle nunha liña do teléfono', false, 'auction'], ['Marea', true, 'game']]) {
  const id = await ana.page.evaluate(async ([url, title, moment]) => {
    const one = new Uint8Array(417);
    one.set([0xff, 0xfb, 0x90, 0]);
    const r = await fetch(`${url}/admin/soundtrack?${new URLSearchParams({ board: 'default', moment, title })}`, { method: 'POST', headers: { 'X-Requested-With': 'ptaspoly' }, body: new Blob(Array(400).fill(one)) });
    return (await r.json()).id;
  }, [API, title, moment]);
  await api(ana.page, 'PATCH', `/admin/soundtrack/${id}`, { active });
}
// the mailbox: an answer for Bea, and a long message waiting for the administration
{
  const { id } = await api(bea.page, 'POST', '/feedback', { kind: 'idea', text: 'Estaría bien poder elegir cuántas casiñas hacen falta para levantar la iglesia.' });
  await api(ana.page, 'POST', `/admin/feedback/${id}/reply`, { text: '¡Buena idea! La apuntamos para una de las próximas versiones.' });
  await api(bea.page, 'POST', '/feedback', { kind: 'bug', text: `Al girar el móvil en mitad de una subasta, el botón de pujar se queda debajo del teclado. Lo grabé aquí: https://example.com/${'muylargo'.repeat(12)}` });
}
const { id: lobbyId } = await api(ana.page, 'POST', '/games', { name: 'Sala de espera', board_id: 'usc' });
// the BoyBerry (#251): its room, with tokens of its own to choose from, and a game under way
const { id: berryLobby } = await api(ana.page, 'POST', '/games', { name: 'Sala del BoyBerry', board_id: 'boyberry' });
await api(bea.page, 'POST', `/games/${berryLobby}/join`, {});
const { id: berryGame } = await api(ana.page, 'POST', '/games', { name: 'Noche en el BoyBerry', board_id: 'boyberry' });
await api(bea.page, 'POST', `/games/${berryGame}/join`, {});
{
  const g = await api(ana.page, 'POST', `/games/${berryGame}/start`);
  const id = Object.fromEntries(g.participants.map((x) => [x.name, x.engine_id]));
  await api(ana.page, 'POST', `/test/games/${berryGame}/state`, { properties: {
    s01: { owner: id.Ana, level: 5 }, s02: { owner: id.Ana, level: 4 }, s09: { owner: id.Bea }, s21: { owner: id.Bea, level: 5 }, s22: { owner: id.Bea, level: 4 }, s11: { owner: id.Ana, mortgaged: true } } });
  // a turn already played, so the dice and what happened are on the curtain
  const first = g.participants.find((x) => x.id === g.current_participant_id).name === 'Ana' ? ana : bea;
  await api(ana.page, 'POST', '/test/dice', { rolls: [[2, 4]] });
  for (const type of ['roll', 'buy']) await api(first.page, 'POST', `/games/${berryGame}/actions`, { type, version: (await api(first.page, 'GET', `/games/${berryGame}`)).version });
}
let chatGame;
// friends (#26): Ana and Bea are friends; someone with a long name asked Ana and is waiting; Ana asked someone else
{
  const { code } = await api(ana.page, 'GET', '/friends');
  const { friendship_id: fid } = await api(bea.page, 'POST', '/friends/requests', { code });
  await api(ana.page, 'POST', `/friends/requests/${fid}/accept`);
  const carmen = await register('María del Carmen Fernández de la Peña');
  await api(carmen.page, 'POST', '/friends/requests', { code });
  const xoan = await register('Xoán');
  await api(ana.page, 'POST', '/friends/requests', { code: (await api(xoan.page, 'GET', '/friends')).code });
  // a chat with names of every length: yours and theirs, a square, a mention, a picture and one deleted
  ({ id: chatGame } = await api(ana.page, 'POST', '/games', { name: 'Charla con nombres largos', board_id: 'usc' }));
  for (const p of [bea, carmen]) await api(p.page, 'POST', `/games/${chatGame}/join`, {});
  const { participants } = await api(ana.page, 'POST', `/games/${chatGame}/start`);
  const nick = participants.find((x) => x.name === 'Ana').username;
  const image = await ana.page.evaluate(() => { const c = document.createElement('canvas'); c.width = 600; c.height = 400; const x = c.getContext('2d'); x.fillStyle = '#2f7f86'; x.fillRect(0, 0, 600, 400); return c.toDataURL('image/png').split(',')[1]; });
  const say = (p, text, more = {}) => api(p.page, 'POST', `/games/${chatGame}/messages`, { text, ...more });
  await say(ana, 'Hola');
  await say(bea, 'Hola');
  await say(carmen, 'Hola');
  await say(carmen, `@${nick} ¿me vendes #Xornalismo o te lo piensas?`);
  await api(carmen.page, 'DELETE', `/games/${chatGame}/messages/${(await say(carmen, 'Nada, nada')).id}`);
  sql(`UPDATE users SET email_verified_at = UTC_TIMESTAMP() WHERE email LIKE 'mariadelcarmen%.layout.${stamp}@example.com'`);
  await say(carmen, 'Mira', { image });
  await say(ana, 'Pues ya veremos');
  await carmen.ctx.close();
  await xoan.ctx.close();
}
// open rooms for «Buscar partida» (#34): one with a long name and every optional rule, one plain
await api(ana.page, 'POST', '/games', { name: 'Partida abierta para quien quiera jugar los fines de semana', board_id: 'usc', public: true,
  settings: { rules: { streetlights: true, auction_mode: 'off', limited_buildings: true, max_rounds: 30 } } });
await api(ana.page, 'POST', '/games', { name: 'Sala abierta', board_id: 'default', public: true });

// a room with a bot (#250): its mark, and the «Añadir bot» button with its help
const botLobby = await api(ana.page, 'POST', '/games', { name: 'Con un bot', board_id: 'default' });
await api(ana.page, 'POST', `/games/${botLobby.id}/bots`);

// the practice game (v3): somebody who has just arrived, with the first advice on screen
const pau = await register('Pau');
const { id: practiceId } = await api(pau.page, 'POST', '/games/practice');

// somebody whose days to confirm the address are over (v3)
const late = await register('Tarde');
await api(late.page, 'POST', '/test/confirm-days-over');

/** another started game between the two, and who plays first in it */
async function another(name, settings = undefined) {
  const { id } = await api(ana.page, 'POST', '/games', { name, board_id: 'default', settings });
  await api(bea.page, 'POST', `/games/${id}/join`, {});
  const g = await api(ana.page, 'POST', `/games/${id}/start`);
  const ids = Object.fromEntries(g.participants.map((x) => [x.name, x.engine_id]));
  const first = g.participants.find((x) => x.id === g.current_participant_id).name === 'Ana' ? ana : bea;
  const play = async (type) => {
    const now = await api(first.page, 'GET', `/games/${id}`);
    return api(first.page, 'POST', `/games/${id}/actions`, { type, version: now.version });
  };
  return { id, ids, first, play };
}
// an open auction: the first player lands on a free street and sends it to auction
const auctionGame = await another('Con subasta');
await api(auctionGame.first.page, 'POST', '/test/dice', { rolls: [[1, 2]] });
await auctionGame.play('roll');
await auctionGame.play('decline');
// a debt: no cash, lands on the other's church (4 casiñas and then the iglesia), owns streets to mortgage and a casiña to sell
const debtGame = await another('Con deuda');
const other = debtGame.first === ana ? bea : ana;
await api(debtGame.first.page, 'POST', `/test/games/${debtGame.id}/state`, {
  players: { [debtGame.ids[debtGame.first.name]]: { cash: 100, position: 10 } },
  properties: { s07: { owner: debtGame.ids[other.name], level: 5 }, s06: { owner: debtGame.ids[other.name], level: 4 }, s08: { owner: debtGame.ids[other.name], level: 4 }, s21: { owner: debtGame.ids[debtGame.first.name] },
    s09: { owner: debtGame.ids[debtGame.first.name] }, s15: { owner: debtGame.ids[debtGame.first.name], level: 1 },
    s16: { owner: debtGame.ids[debtGame.first.name] }, s17: { owner: debtGame.ids[debtGame.first.name] } }
});
// a counter-offer waiting for Ana, to read it and to answer it with another
const dealGame = await another('Con contraoferta');
{
  const g = await api(ana.page, 'GET', `/games/${dealGame.id}`);
  const seat = (p) => g.participants.find((x) => x.name === p.name).id;
  const [a, b] = [ana, bea].map((p) => dealGame.ids[p.name]);
  await api(ana.page, 'POST', `/test/games/${dealGame.id}/state`, {
    properties: { s16: { owner: a }, s09: { owner: a }, t01: { owner: a }, s05: { owner: b }, s04: { owner: b }, s15: { owner: b } }
  });
  const trades = `/games/${dealGame.id}/trades`;
  const first = await api(ana.page, 'POST', trades, { to: seat(bea), give: { squares: ['s16'], cash: 30 }, receive: { squares: ['s05'], cash: 200 } });
  await api(bea.page, 'POST', trades, { to: seat(ana), give: { squares: ['s05'], cash: 100 }, receive: { squares: ['s09', 's16'] }, note: 'Con Porta do Sol y la playa, hecho', counter_of: first.id });
}
// a finished game, for «Revancha» (Nueva partida filled in with it)
const doneGame = await another('Partida de los domingos con nombre largo', { rules: { streetlights: true, max_rounds: 30 } });
{ const g = await api(bea.page, 'GET', `/games/${doneGame.id}`); await api(bea.page, 'POST', `/games/${doneGame.id}/actions`, { type: 'resign', version: g.version }); }
// «Noche de farolas»: 10 ptas, nothing to sell, and the 200 ptas tax on square 4
const nightGame = await another('Con farolas', { rules: { streetlights: true } });
await api(nightGame.first.page, 'POST', `/test/games/${nightGame.id}/state`, {
  players: { [nightGame.ids[nightGame.first.name]]: { cash: 10, position: 0 } }
});
await api(nightGame.first.page, 'POST', '/test/dice', { rolls: [[1, 3]] });
await nightGame.play('roll');
// the scripted dice are one queue for the whole server, and each call replaces it: queue right before the roll
await api(debtGame.first.page, 'POST', '/test/dice', { rolls: [[1, 2]] }); // 10 -> 13
await debtGame.play('roll');

/** the screens: [name, path, prepare(page)?] */
const tabTo = (label) => async (page) => {
  await page.getByRole('tab', { name: new RegExp(label) }).first().click().catch(() => {});
  await page.waitForTimeout(300);
};
/** «Propiedades» in one of its other views (#184), without saving it on the account: only what this page reads */
const propsView = (view) => async (page) => {
  const url = `${BASE}/api/me`;
  await page.route(url, async (route) => {
    if (route.request().method() !== 'GET') return route.continue();
    const res = await route.fetch();
    const body = await res.json();
    await route.fulfill({ response: res, json: { ...body, ui_prefs: { ...body.ui_prefs, props_view: view } } });
  });
  await page.reload();
  await page.getByRole('tab', { name: /Propiedades/ }).first().click({ timeout: 20000 }); // the whole game loads again
  await page.locator(`.view.${view}`).waitFor({ timeout: 10000 });
  if (view === 'table') await page.locator('.pile').first().click();
  await page.unroute(url);
};
// what Bea has won: with levels, with long names, and a secret one that Ana does not have
{
  const id = sql(`SELECT id FROM users WHERE email = 'bea.layout.${stamp}@example.com'`).trim();
  const won = { night_owl: 1, late_nights: 2, table_hours: 2, first_deed: 1, whole_street: 1, houses: 3, church: 1, rents: 2, up_to_the_neck: 1, streetlights: 1, winner: 2, full_table: 1, vip: 1 };
  sql(Object.entries(won).map(([key, level]) => `REPLACE INTO achievements VALUES (NULL, ${id}, '${key}', ${level}, NOW(), NULL, NULL, 1, NOW())`).join('; '));
  sql(`UPDATE users SET showcase = JSON_ARRAY('late_nights', 'church', 'vip') WHERE id = ${id}`);
}
const SCREENS = [
  ['inicio', '/'],
  ['practica-bienvenida', '/welcome', null, pau],
  ['practica-inicio', '/', null, pau],
  ['practica', `/games/${practiceId}`, async (page) => { await page.locator('.tip').waitFor({ timeout: 8000 }); }, pau],
  // friends (#26): on a phone three tabs, on a wide screen two columns
  ['amigos', '/friends#amistades', null, ana],
  ['amigos-solicitudes', '/friends#solicitudes', null, ana],
  ['amigos-anadir', '/friends#anadir', async (page) => {
    await page.getByLabel('@nick o código de amistad').fill('@nadie-con-este-nick');
    await page.getByText('No hay nadie con ese @nick o código.').waitFor({ timeout: 5000 }).catch(() => {});
  }, ana],
  ['amigos-menu', '/friends#amistades', async (page) => {
    await page.getByRole('button', { name: /^Más opciones: Bea/ }).click({ timeout: 5000 }).catch(() => {});
  }, ana],
  ['sala-invitar-amistades', `/games/${lobbyId}`, async (page) => {
    await page.getByRole('button', { name: 'Invitar amistades' }).click({ timeout: 5000 }).catch(() => {});
    await page.getByRole('dialog').waitFor({ timeout: 5000 }).catch(() => {});
    // the sheet fades in: axe must not measure contrast halfway through
    await page.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running' || a.effect?.getComputedTiming().iterations === Infinity), null, { timeout: 5000 }).catch(() => {});
  }, ana],
  ['sala-con-bot', `/games/${botLobby.id}`, null, ana],
  // the same room for someone who has just opened its link, and its sharing sheet
  ['sala-sin-unirse', `/games/${botLobby.id}`, async (page) => { await page.getByRole('button', { name: 'Unirme' }).waitFor({ timeout: 8000 }); }, bea],
  ['sala-compartir', `/games/${botLobby.id}`, async (page) => {
    await page.getByRole('button', { name: 'Compartir enlace' }).click({ timeout: 5000 });
    await page.getByRole('dialog', { name: 'Compartir enlace' }).waitFor({ timeout: 5000 });
    await page.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running' || a.effect?.getComputedTiming().iterations === Infinity), null, { timeout: 5000 }).catch(() => {});
  }, ana],
  ['partidas', '/games'],
  ['nueva-partida', '/games/new'],
  ['revancha', `/games/new?revancha=${doneGame.id}`, async (page) => { await page.getByRole('checkbox', { name: /Bea/ }).waitFor({ timeout: 8000 }); }, ana],
  ['tableros', '/boards/default', async (page) => { await page.getByRole('heading', { name: 'Calles' }).waitFor({ timeout: 8000 }); }],
  ['tablero-boyberry', '/boards/boyberry', async (page) => { await page.getByRole('heading', { name: 'Calles' }).waitFor({ timeout: 8000 }); }],
  ['boyberry-partida', `/games/${berryGame}`, null, ana],
  // one of its deeds: Tradicional prints them on light paper, and here they are of the night
  ['boyberry-calle', `/games/${berryGame}`, async (page) => {
    await page.locator('.board .sq').nth(1).click({ timeout: 5000 });
    await page.locator('.deed').first().waitFor({ timeout: 5000 });
    await page.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running' || a.effect?.getComputedTiming().iterations === Infinity), null, { timeout: 5000 }).catch(() => {});
  }, ana],
  ['boyberry-ficha', `/games/${berryLobby}`, async (page) => {
    await page.getByRole('button', { name: /^Cambiar ficha/ }).click({ timeout: 5000 });
    await page.getByRole('dialog', { name: 'Elige tu ficha' }).waitFor({ timeout: 5000 });
    await page.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running' || a.effect?.getComputedTiming().iterations === Infinity), null, { timeout: 5000 }).catch(() => {});
  }, ana],
  ['perfil', '/profile', async (page) => { await page.locator('.head h1').waitFor({ timeout: 8000 }); }],
  ['logros', '/achievements', async (page) => { await page.locator('.line + .grid').first().waitFor({ timeout: 8000 }); }],
  ['logros-uno', '/achievements', async (page) => {
    await page.getByRole('button', { name: /^Horas de mesa/ }).click({ timeout: 8000 });
    await page.getByRole('dialog', { name: 'Horas de mesa' }).waitFor({ timeout: 3000 });
  }],
  ['perfil-escritura', '/profile', async (page) => {
    await page.getByRole('button', { name: 'Compartir' }).click({ timeout: 8000 });
    await page.getByRole('dialog').getByRole('img').waitFor({ timeout: 8000 });
    await page.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running' || a.effect?.getComputedTiming().iterations === Infinity), null, { timeout: 5000 }).catch(() => {});
  }],
  ['perfil-amistad', '/friends', async (page) => {
    await page.getByRole('link', { name: /^Bea/ }).click({ timeout: 8000 });
    await page.locator('.head h1').waitFor({ timeout: 8000 });
  }, ana],
  // everything she has won, by groups, and one of them next to yours
  ['logros-amistad', '/friends', async (page) => {
    await page.getByRole('link', { name: /^Bea/ }).click({ timeout: 8000 });
    await page.getByRole('button', { name: 'Ver sus logros' }).click({ timeout: 8000 });
    await page.getByRole('dialog', { name: 'Logros de Bea' }).waitFor({ timeout: 3000 });
  }, ana],
  ['logros-amistad-uno', '/friends', async (page) => {
    await page.getByRole('link', { name: /^Bea/ }).click({ timeout: 8000 });
    await page.getByRole('button', { name: /^Trasnochar es vivir/ }).click({ timeout: 8000 });
    await page.getByRole('dialog', { name: 'Trasnochar es vivir' }).getByText(/^(Tú también|Aún no) lo tienes$/).waitFor({ timeout: 5000 });
  }, ana],
  ['estadisticas', '/profile/numbers', async (page) => { await page.getByRole('heading', { name: 'Suerte' }).waitFor({ timeout: 8000 }); }],
  ['estadisticas-amistad', '/friends', async (page) => {
    await page.getByRole('link', { name: /^Bea/ }).click({ timeout: 8000 });
    await page.getByRole('link', { name: 'Ver todas las estadísticas' }).click({ timeout: 8000 });
    await page.getByRole('heading', { name: 'Suerte' }).waitFor({ timeout: 8000 });
  }, ana],
  ['perfil-editar', '/profile/edit'],
  // a phone or a tablet opens a sheet from its row; a computer has everything in the page
  ['perfil-ficha', '/profile/edit', async (page) => {
    await page.getByRole('heading', { name: 'Editar perfil' }).waitFor({ timeout: 5000 });
    const row = page.getByRole('button', { name: /^Ficha y color/ });
    if (await row.isVisible()) { await row.click(); await page.getByRole('dialog', { name: 'Ficha y color' }).waitFor({ timeout: 3000 }); }
  }],
  ['ajustes', '/settings'],
  ['ajustes-apariencia', '/settings#p-appearance'],
  ['ajustes-avisos', '/settings#p-notifications', async (page) => {
    for (const g of ['La partida', 'Amistades']) await page.locator('summary', { hasText: g }).click({ timeout: 5000 });
    await page.getByRole('checkbox', { name: 'Horas de silencio' }).waitFor({ timeout: 3000 });
  }],
  ['ajustes-datos', '/settings#p-data'],
  // background music on: its volume slider under the box (it saves the preference, so it is in SHARED)
  ['ajustes-musica', '/settings#p-play', async (page) => {
    const box = page.getByRole('checkbox', { name: /^Música de fondo/ });
    if (!(await box.isChecked().catch(() => true))) await box.check().catch(() => {});
    await page.getByRole('slider', { name: 'Volumen de la música' }).waitFor({ timeout: 3000 }).catch(() => {});
  }],
  // two-step verification (#129): the QR step, for someone who does not have it yet
  ['ajustes-2fa', '/settings#p-security', async (page) => {
    const box = page.locator('#p-security');
    await box.getByRole('button', { name: 'Empezar' }).waitFor({ timeout: 5000 }).catch(() => {});
    await box.getByLabel('Contraseña actual').last().fill(PASSWORD).catch(() => {});
    await box.getByRole('button', { name: 'Empezar' }).click({ timeout: 3000 }).catch(() => {});
    await box.getByRole('img', { name: /Código QR/ }).waitFor({ timeout: 5000 }).catch(() => {});
  }, bea],
  ['admin-resumen', '/admin', async (page) => { await page.getByRole('heading', { name: 'Por hacer' }).waitFor({ timeout: 5000 }); }, ana],
  // a phone or a tablet opens a sheet from the row of an account; a computer has it all in the table
  ['admin-cuenta', '/admin?tab=users', async (page) => {
    await page.locator('[data-user-row]').first().waitFor({ timeout: 5000 });
    const row = page.locator('[data-user-row] > button').filter({ hasNotText: 'Admin' }).first();
    if (!(await row.count())) return;
    await row.click();
    await page.getByRole('dialog').waitFor({ timeout: 3000 });
    await page.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running' || a.effect?.getComputedTiming().iterations === Infinity), null, { timeout: 5000 }).catch(() => {});
  }, ana],
  ['admin-usuarias', '/admin?tab=users', null, ana],
  ['buzon', '/feedback', async (page) => { await page.getByText('Respuesta de').waitFor({ timeout: 5000 }); }, bea],
  ['admin-buzon', '/admin?tab=feedback', async (page) => { await page.getByRole('button', { name: 'Contestar', exact: true }).first().click({ timeout: 5000 }); await page.getByRole('button', { name: 'Enviar respuesta' }).waitFor(); }, ana],
  ['admin-banda-sonora', '/admin?tab=soundtrack', async (page) => { await page.getByRole('button', { name: /^Renombrar\s+Marea/ }).first().click({ timeout: 5000 }); await page.getByLabel('Nombre de la pista').waitFor(); }, ana],
  ['admin-solicitudes', '/admin?tab=requests', null, ana],
  ['portada', '/hello', async (page) => { await page.locator('.show .board').waitFor(); }, guest],
  ['entrar', '/login', null, guest],
  ['crear-cuenta', '/register', async (page) => { await page.getByRole('button', { name: 'Crear cuenta' }).waitFor({ timeout: 8000 }); }, guest],
  ['confirmar-correo', '/', async (page) => { await page.getByRole('button', { name: 'Cambiar el correo' }).click({ timeout: 8000 }); }, late],
  // the waiting list only shows with the registration closed (v3)
  ['pedir-acceso', '/join', async (page) => {
    await page.route('**/api/public/registration', (r) => r.fulfill({ json: { open: false } }));
    await page.goto(`${BASE}/join`);
    await page.getByRole('button', { name: 'Pedir acceso' }).waitFor({ timeout: 8000 });
    await page.unroute('**/api/public/registration');
  }, guest],
  ['buscar-partida', '/games/public', null, bea],
  ['menu-cuenta', '/', async (page) => {
    await page.getByRole('button', { name: /menú de tu cuenta$/ }).click();
    await page.getByRole('link', { name: 'Ajustes' }).waitFor({ timeout: 3000 }).catch(() => {});
  }],
  ['ayuda', '/help'],
  ['novedades', '/news'],
  // the premiere of v3, also before it has its number: the list the server gives plus that version
  ['novedades-v3', '/news', async (page) => {
    await page.route('**/help/changelog*', async (r) => {
      const j = await (await r.fetch()).json();
      await r.fulfill({ json: { ...j, versions: [{ version: 'v3.0.0', date: '2027-01-02', markdown: '### Tu perfil y tus amistades\n- **Una novedad.** Y su explicación.\n\n### Arreglado\n- Otra.' }, ...j.versions.filter((v) => v.version !== 'v3.0.0')] } });
    });
    await page.reload();
    await page.getByRole('heading', { name: 'Abre el BoyBerry' }).waitFor({ timeout: 8000 });
    await page.getByText('Todo lo que cambia').click();
    await page.getByText('Tu perfil y tus amistades').click(); // and one of its sections
    await page.getByText('Una novedad.').waitFor({ timeout: 5000 });
  }],
  ['privacidad', '/privacy'],
  ['partida', `/games/${gid}`],
  ['partida-jugadoras', `/games/${gid}`, async (page) => {
    // a phone opens the detail from the money under the board; a desktop has the tab (#151)
    const strip = page.locator('button.strip');
    if (await strip.isVisible()) await strip.click();
    else await page.getByRole('tab', { name: /Jugadoras/ }).click();
    await page.waitForTimeout(300);
  }],
  // the corner of the jail: who is inside, who is passing by and how to leave
  ['casilla-carcel', `/games/${debtGame.id}`, async (page) => {
    await page.locator('.board .sq').nth(10).click({ timeout: 5000 });
    await page.getByRole('dialog', { name: /^Cruising/ }).waitFor({ timeout: 3000 });
    await page.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running' || a.effect?.getComputedTiming().iterations === Infinity), null, { timeout: 5000 }).catch(() => {});
  }, other],
  ['partida-reglas', `/games/${gid}`, async (page) => {
    // «Reglas»: above the board on a desktop, a book in the header on a phone
    await page.getByRole('button', { name: 'Reglas', exact: true }).filter({ visible: true }).first().click({ timeout: 5000 });
    await page.getByRole('dialog', { name: 'Reglas de esta partida' }).waitFor({ timeout: 3000 });
  }],
  ['partida-propiedades', `/games/${gid}`, tabTo('Propiedades')],
  ...['deeds', 'cards', 'table'].map((v) => [`propiedades-${v}`, `/games/${debtGame.id}`, propsView(v), debtGame.first]),
  ['partida-tratos', `/games/${gid}`, tabTo('Tratos')],
  ['partida-proponer', `/games/${gid}`, async (page) => {
    // #183: the trade form (steps on a phone, the whole table on a computer)
    await tabTo('Tratos')(page);
    await page.getByRole('button', { name: /Proponer intercambio/ }).click().catch(() => {});
    await page.waitForTimeout(300);
  }],
  ['partida-proponer-enviar', `/games/${gid}`, async (page) => {
    // phones: the last step, the summary; computers: the same table
    await tabTo('Tratos')(page);
    // (the trade begun in the screen before is still there, and then there is nothing to press)
    const propose = page.getByRole('button', { name: /Proponer intercambio/ });
    await propose.or(page.getByRole('button', { name: 'Añadir 10' }).first()).first().waitFor({ timeout: 8000 });
    if (await propose.isVisible()) await propose.click();
    await page.getByRole('button', { name: 'Añadir 10' }).first().click().catch(() => {});
    for (let i = 0; i < 3; i++) {
      const next = page.locator('.trades').getByRole('button', { name: 'Siguiente' });
      if (!(await next.isVisible())) break;
      await next.click();
    }
    await page.waitForTimeout(300);
  }],
  ['contraoferta-recibida', `/games/${dealGame.id}`, tabTo('Tratos'), ana],
  ['contraoferta', `/games/${dealGame.id}`, async (page) => {
    // something taken out, something put in, another sum, and the list of what else there is
    await tabTo('Tratos')(page);
    const box = page.locator('.trades');
    await box.getByRole('button', { name: 'Contraoferta' }).click();
    await box.getByRole('button', { name: 'Quitar Porta do Sol' }).click();
    await box.getByRole('button', { name: 'Añadir 10' }).first().click();
    await box.getByRole('button', { name: 'Añadir algo de Bea' }).click();
    await box.getByRole('button', { name: /^Rúa Tide/ }).click();
    await page.waitForTimeout(300);
  }, ana],
  ['partida-chat', `/games/${gid}`, tabTo('Chat')],
  ['chat-nombres', `/games/${chatGame}`, tabTo('Chat'), ana],
  ['chat-letra-grande', `/games/${chatGame}`, async (page) => { await tabTo('Chat')(page); await page.evaluate(() => { document.documentElement.dataset.text = 'xlarge'; }); await page.waitForTimeout(400); /* the header is measured again */ }, ana],
  ['partida-historial', `/games/${gid}`, tabTo('Historial')],
  ['partida-otra', `/games/${gid}`, null, them],
  ['subasta', `/games/${auctionGame.id}`, async (page) => {
    await page.locator('.auction').first().getByRole('button', { name: /Tu puja|Cambiar mi puja/ }).click().catch(() => {});
    await page.waitForTimeout(300);
  }, auctionGame.first === ana ? bea : ana],
  ['deuda-banco', `/games/${debtGame.id}`, null, debtGame.first],
  ['deuda-a-mano', `/games/${debtGame.id}`, async (page) => {
    await page.getByRole('tab', { name: 'Lo hago yo' }).click({ timeout: 10000 }).catch((e) => console.error(`  (deuda-a-mano: «Lo hago yo» ${e.message.split('\n')[0]})`));
    await page.waitForTimeout(300);
  }, debtGame.first],
  ['admin-partidas', '/admin?tab=games', async (page) => {
    await page.locator('[data-game-row]').getByRole('button', { expanded: false }).first().click({ timeout: 5000 });
    await page.getByText('Patrimonio').first().waitFor(); // one unfolded: its summary
  }, ana], // the administration, whoever has the first turn
  ['espectador', `/games/${auctionGame.id}?admin=active`, null, ana],
  ['farolas', `/games/${nightGame.id}`, null, nightGame.first],
  ['partida-final', `/games/${doneGame.id}`, async (page) => { await page.locator('.end .podium li').first().waitFor({ timeout: 8000 }); }, ana],
  ['partida-estadisticas', `/games/${auctionGame.id}/stats`, async (page) => { await page.locator('table').first().waitFor({ timeout: 8000 }); }],
  ['partida-estadisticas-final', `/games/${doneGame.id}/stats`, async (page) => { await page.locator('.chart').waitFor({ timeout: 8000 }); }, ana],
  ['partida-no-existe', '/games/noexiste']
];

/** runs in the page: what is wrong with the layout right now */
function inspect() {
  const W = window.innerWidth;
  const out = [];
  const doc = document.documentElement;
  if (doc.scrollWidth > W + 1) out.push(`the page scrolls sideways (${doc.scrollWidth}px for ${W}px)`);
  // a game on a phone: each tab other than the board is one screen, and only its own box scrolls
  if (document.querySelector('.layout.on-panel') && doc.scrollHeight > window.innerHeight + 1) out.push(`a game tab moves the whole page (${doc.scrollHeight}px for ${window.innerHeight}px)`);
  // the bar at the top (#299): its sections, the turns badge and the account never touch, and are big enough to tap
  const bar = [...document.querySelectorAll('body header nav a, body header .turns, body header .account > button')].filter((e) => e.closest('header')?.querySelector('.top')).map((e) => e.getBoundingClientRect()).sort((a, b) => a.left - b.left);
  bar.forEach((b, i) => {
    if (i && b.left < bar[i - 1].right - 1) out.push(`two things overlap in the top bar (${Math.round(bar[i - 1].right - b.left)}px)`);
    if (b.width < 40 || b.height < 36) out.push(`something in the top bar is too small to tap (${Math.round(b.width)}×${Math.round(b.height)})`);
  });
  // the game's tabs: every icon at the same height, with a mark (a turn, a trade, a message) or without
  const tops = [...document.querySelectorAll('.tabs [role=tab] .icon')].map((i) => Math.round(i.getBoundingClientRect().top));
  if (tops.length && Math.max(...tops) - Math.min(...tops) > 1) out.push(`the icons of the game's tabs are not level (${tops.join(', ')})`);
  for (const m of document.querySelectorAll('.tabs [role=tab] .count')) if (getComputedStyle(m).backgroundColor === 'rgba(0, 0, 0, 0)') out.push('the mark on a game tab has no colour');
  if (location.pathname.includes('/games/') && document.querySelector('.layout') && document.querySelector('footer')) out.push('the footer shows inside a game');
  // the chat: every message with the same header, however long the name, with its text right under it
  const talk = [...document.querySelectorAll('.wall ol > li')];
  const heads = talk.map((li) => Math.round(li.querySelector('.meta').getBoundingClientRect().height));
  if (heads.length && Math.max(...heads) - Math.min(...heads) > 1) out.push(`the headers of the chat's messages are not alike (${heads.join(', ')}px)`);
  for (const li of talk) {
    const who = li.querySelector('.meta strong').textContent, body = li.querySelector('.meta').nextElementSibling;
    const said = Math.max(...[...li.querySelectorAll('.meta strong, .meta time')].map((e) => e.getBoundingClientRect().bottom));
    if (body && body.getBoundingClientRect().top - said > 14) out.push(`a hole of ${Math.round(body.getBoundingClientRect().top - said)}px over what «${who}» says in the chat`);
    if (li.scrollWidth > li.clientWidth + 1 || li.getBoundingClientRect().right > li.parentElement.getBoundingClientRect().right + 1) out.push(`a message of «${who}» goes out of its box in the chat`);
  }
  // getComputedStyle up the tree for every pair of controls is what made this slow: once per element
  const memo = (fn) => { const seen = new Map(); return (el) => { if (!seen.has(el)) seen.set(el, fn(el)); return seen.get(el); }; };
  // a modal dialog open (a sheet): what is behind it cannot be used, only what is in it counts
  const modal = [...document.querySelectorAll('[aria-modal="true"]')].find((m) => m.getBoundingClientRect().height > 0);
  const shown = (el) => {
    const r = el.getBoundingClientRect();
    if (r.width < 3 || r.height < 3) return false;
    if (modal && !modal.contains(el)) return false;
    // what a closed <details> folds away is not on screen, even if the browser still gives it a box
    // (also a <summary> inside another one that is closed)
    for (let fold = el.closest('details'); fold; fold = fold.parentElement?.closest('details')) {
      if (!fold.open && !fold.querySelector(':scope > summary')?.contains(el)) return false;
    }
    for (let a = el; a; a = a.parentElement) {
      const cs = getComputedStyle(a);
      if (cs.display === 'none' || cs.visibility === 'hidden' || Number(cs.opacity) === 0) return false;
      if (a.inert || a.getAttribute('aria-hidden') === 'true') return false;
    }
    return true;
  };
  const name = memo((el) => (el.getAttribute('aria-label') || el.innerText || el.getAttribute('title') || el.value || el.getAttribute('placeholder') || el.tagName).replace(/\s+/g, ' ').trim().slice(0, 40));
  const where = (el) => (el.id ? `#${el.id}` : el.className && typeof el.className === 'string' ? `.${el.className.trim().split(/\s+/)[0]}` : el.tagName.toLowerCase());
  const els = [...document.querySelectorAll('button, a.btn, [role=tab], input:not([type=hidden]), select, textarea, summary')].filter(shown);
  const onBoard = memo((el) => !!el.closest('.board, .square, .piece'));
  for (const el of els) {
    const r = el.getBoundingClientRect();
    const label = name(el);
    // a row made to slide sideways ([data-slides]): its items are reached by sliding it, as long as the row itself fits
    const slider = el.closest('[data-slides]');
    if (slider) {
      const sr = slider.getBoundingClientRect();
      if (sr.left < -1 || sr.right > W + 1) out.push(`a sliding row goes off the screen: ${where(slider)}`);
      if (getComputedStyle(slider).overflowX !== 'auto' && getComputedStyle(slider).overflowX !== 'scroll' && slider.scrollWidth > slider.clientWidth + 1) out.push(`a sliding row cannot slide: ${where(slider)}`);
    }
    if (!slider && (r.left < -1 || r.right > W + 1)) out.push(`off the screen sideways: «${label}»`);
    // a dialog fixed to the screen is not clipped by the boxes it is written inside: stop there
    let fixedAt = null;
    for (let f = el; f && f !== document.body; f = f.parentElement) if (getComputedStyle(f).position === 'fixed') { fixedAt = f; break; }
    let box = r; // what has to fit: the control, or from its sliding row outwards, the row
    for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
      if (fixedAt && !fixedAt.contains(a)) break;
      const cs = getComputedStyle(a);
      if (cs.overflowX === 'visible' && cs.overflowY === 'visible') continue;
      if (a.hasAttribute('data-slides')) { box = a.getBoundingClientRect(); continue; } // reached by sliding the row
      const ar = a.getBoundingClientRect();
      if (box.left < ar.left - 1 || box.right > ar.right + 1) {
        out.push(`${cs.overflowX === 'auto' || cs.overflowX === 'scroll' ? 'hidden in a sideways scroll of' : 'cut by'} ${where(a)}: «${label}»`);
        break;
      }
    }
    const tag = el.tagName;
    // the tick of a chosen option (.choice.on) sticks out of its corner on purpose and counts as scroll:
    // there, what has to fit is what the option says
    let overflows = el.scrollWidth > el.clientWidth + 2;
    if (overflows && el.matches('.choice.on')) {
      const said = document.createRange(); said.selectNodeContents(el);
      const t = said.getBoundingClientRect(); overflows = t.left < r.left - 1 || t.right > r.right + 1;
    }
    if (tag !== 'INPUT' && tag !== 'SELECT' && tag !== 'TEXTAREA' && !onBoard(el) && overflows) {
      out.push(`its text does not fit (${el.scrollWidth}px in ${el.clientWidth}px): «${label}»`);
    }
  }
  // overlapping controls (the board's squares and pieces sit on each other on purpose)
  const pinned = memo((el) => { for (let a = el; a; a = a.parentElement) { const p = getComputedStyle(a).position; if (p === 'fixed' || p === 'sticky') return a; } return null; });
  // the same inside a sheet: its foot stays in sight and the rest of the sheet scrolls under it
  const footOf = (foot, sheet) => foot !== sheet && sheet.contains(foot) && getComputedStyle(foot).position === 'sticky';
  const free = els.filter((el) => !onBoard(el));
  // what is seen of each one: in a box that scrolls, the part scrolled out of it is over nothing
  const seenOf = (el) => {
    let { left, right, top, bottom } = el.getBoundingClientRect();
    for (let a = el; a && a !== document.body; a = a.parentElement) {
      const cs = getComputedStyle(a);
      if (a !== el && (cs.overflowY === 'auto' || cs.overflowY === 'scroll')) {
        const box = a.getBoundingClientRect();
        top = Math.max(top, box.top); bottom = Math.min(bottom, box.bottom);
      }
      if (cs.position === 'fixed') break;
    }
    return { left, right, top, bottom };
  };
  const rect = new Map(free.map((el) => [el, seenOf(el)]));
  for (let i = 0; i < free.length; i++) {
    for (let j = i + 1; j < free.length; j++) {
      const a = free[i], b = free[j];
      const ra = rect.get(a), rb = rect.get(b);
      // far apart: no need to look further (the cheap test first)
      if (ra.right <= rb.left || rb.right <= ra.left || ra.bottom <= rb.top || rb.bottom <= ra.top) continue;
      if (a.contains(b) || b.contains(a)) continue;
      // a bar fixed to the screen over content that scrolls under it is fine
      const pa = pinned(a), pb = pinned(b);
      if (!pa !== !pb || (pa && pb && (footOf(pa, pb) || footOf(pb, pa)))) continue;
      const w = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
      const h = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
      if (w > 2 && h > 2) out.push(`«${name(a)}» and «${name(b)}» overlap`);
    }
  }
  // the casiñas on a square fit inside it, whatever the size of the board
  for (const lv of document.querySelectorAll('.board .levels')) {
    const sq = lv.closest('button')?.getBoundingClientRect();
    if (!sq || sq.width < 3) continue;
    // the casiña itself, and the name and price around it (a row more used to push the name out)
    for (const part of [...lv.children, ...lv.closest('.body').querySelectorAll('.name, .price')]) {
      const r = part.getBoundingClientRect();
      if (r.left < sq.left - 0.5 || r.right > sq.right + 0.5 || r.top < sq.top - 0.5 || r.bottom > sq.bottom + 0.5) {
        out.push(`the buildings do not fit on «${lv.closest('button').getAttribute('aria-label')?.slice(0, 40)}»`);
        break;
      }
    }
  }
  // scrolled to the very bottom, nothing may stay hidden under a bar fixed to the screen
  window.scrollTo(0, doc.scrollHeight);
  // and so are the boxes that scroll on their own (a game tab on a phone): what is in them can be reached
  for (const box of document.querySelectorAll('*')) {
    const cs = getComputedStyle(box);
    if ((cs.overflowY === 'auto' || cs.overflowY === 'scroll') && box.scrollHeight > box.clientHeight + 1) box.scrollTop = box.scrollHeight;
  }
  const H = window.innerHeight;
  for (const el of free.filter((e) => !pinned(e))) {
    const r = el.getBoundingClientRect();
    if (r.top < 0 || r.bottom > H) continue;
    const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    // only bars at the bottom of the screen: the header at the top covers what scrolls past it, as it should
    const bar = (() => { for (let a = hit; a; a = a.parentElement) { const p = getComputedStyle(a).position; if (p === 'fixed' || p === 'sticky') return a; } return null; })();
    if (hit && bar && !el.contains(hit) && !hit.contains(el) && bar.getBoundingClientRect().bottom >= H - 2 && bar.getBoundingClientRect().top > H / 2) out.push(`covered by a fixed bar even at the bottom of the page or of its box: «${name(el)}»`);
  }
  window.scrollTo(0, 0);
  return [...new Set(out)];
}

/** WCAG 2.5.8: a scrollbar we have styled is ours, and thinner than 24px: nothing to press within 12px of its middle line,
    wherever its box is scrolled to. axe does not look at this. */
function bars() {
  const out = new Set();
  const modal = [...document.querySelectorAll('[aria-modal="true"]')].at(-1);
  const inPlay = (el) => !modal || modal.contains(el);
  const say = (el) => (el.getAttribute('aria-label') || el.innerText || el.name || el.className).toString().trim().replace(/\s+/g, ' ').slice(0, 40);
  const press = [...document.querySelectorAll('button, a[href], input, select, textarea, summary, [role="option"], [role="tab"]')]
    .filter((el) => inPlay(el) && !el.disabled && el.checkVisibility({ opacityProperty: true, visibilityProperty: true }));
  /** what can be seen of it: cut by the boxes it is in, up to `top` (not included) */
  const seen = (el, top) => {
    let { left, right, top: up, bottom } = el.getBoundingClientRect();
    for (let a = el.parentElement; a && a !== top && a !== document.documentElement; a = a.parentElement) {
      const cs = getComputedStyle(a);
      if (cs.overflowX === 'visible' && cs.overflowY === 'visible') continue;
      const b = a.getBoundingClientRect();
      left = Math.max(left, b.left + a.clientLeft); right = Math.min(right, b.left + a.clientLeft + a.clientWidth);
      up = Math.max(up, b.top + a.clientTop); bottom = Math.min(bottom, b.top + a.clientTop + a.clientHeight);
    }
    return { left, right, top: up, bottom };
  };
  for (const box of document.querySelectorAll('*')) {
    if (box === document.documentElement || !inPlay(box) || !box.checkVisibility()) continue;
    const cs = getComputedStyle(box);
    if (cs.display === 'inline' || (cs.overflowX === 'visible' && cs.overflowY === 'visible')) continue;
    const r = box.getBoundingClientRect(), b = (side) => parseFloat(cs[`border${side}Width`]);
    const wide = box.offsetWidth - box.clientWidth - b('Left') - b('Right'), high = box.offsetHeight - box.clientHeight - b('Top') - b('Bottom');
    for (const [size, sideways] of [[wide, false], [high, true]]) {
      if (size < 2 || size >= 24) continue;
      const mid = (sideways ? r.bottom - b('Bottom') : r.right - b('Right')) - size / 2;
      const shown = seen(box, null);
      for (const el of press) {
        if (el.contains(box)) continue;
        const inside = box.contains(el), e = seen(el, inside ? box : null);
        if (e.right - e.left < 1 || e.bottom - e.top < 1) continue;
        const [from, to] = sideways ? [e.top, e.bottom] : [e.left, e.right];
        // what is inside moves along the bar, so it passes by all of it; what is outside has to be next to it
        const beside = inside || (sideways ? e.right > shown.left && e.left < shown.right : e.bottom > shown.top && e.top < shown.bottom);
        // inside, it is cut where the bar begins
        const edge = inside ? Math.min(to, mid - size / 2) : to;
        if (beside && from < mid + 11.5 && edge > mid - 11.5) out.add(`too near the ${sideways ? 'sideways ' : ''}scrollbar of .${String(box.className).split(' ')[0]}: «${say(el)}»`);
      }
    }
  }
  return [...out];
}

const AXE_SCREENS = new Set(['chat-nombres', 'portada', 'buzon', 'admin-buzon', 'admin-banda-sonora', 'novedades-v3', 'entrar', 'practica', 'practica-bienvenida', 'practica-inicio', 'ayuda', 'tablero-boyberry', 'boyberry-partida', 'boyberry-calle', 'boyberry-ficha', 'perfil', 'logros', 'logros-uno', 'perfil-escritura', 'perfil-amistad', 'logros-amistad', 'logros-amistad-uno', 'estadisticas', 'estadisticas-amistad', 'perfil-editar', 'perfil-ficha', 'ajustes', 'ajustes-apariencia', 'ajustes-avisos', 'ajustes-musica', 'ajustes-datos', 'sala-con-bot', 'partida-tratos', 'partida-proponer', 'partida-proponer-enviar', 'contraoferta-recibida', 'contraoferta', 'amigos', 'amigos-solicitudes', 'amigos-anadir', 'amigos-menu', 'sala-invitar-amistades', 'partida-jugadoras', 'casilla-carcel', 'partida-reglas', 'admin-denuncias', 'partida-denunciar', 'subasta', 'deuda-banco', 'deuda-a-mano', 'partida-historial', 'partida-propiedades', 'admin-partidas', 'espectador', 'ajustes-2fa', 'admin-usuarias', 'admin-solicitudes', 'pedir-acceso', 'crear-cuenta', 'confirmar-correo', 'buscar-partida', 'menu-cuenta', 'farolas', 'tableros', 'propiedades-deeds', 'propiedades-cards', 'propiedades-table', 'revancha', 'partida-final', 'partida-estadisticas', 'partida-estadisticas-final', 'partida-no-existe', 'admin-resumen', 'admin-cuenta', 'sala-sin-unirse', 'sala-compartir']);
/* LAYOUT_THEMES=1: every screen, besides, in the four themes, in light and dark: that what is written still fits with the
   letters of each one, its contrast, and that no letter is one the browser has to invent. Slower: to review before a release,
   with LAYOUT_SIZES=phone-375,desktop-1280 */
/** screens with the colours of a board, always dark: there the shapes of each theme are checked in the dark */
const LOOKED = new Set(['boyberry-partida', 'boyberry-calle', 'boyberry-ficha']);
const LOOKS = process.env.LAYOUT_THEMES ? ['tradicional', 'casina', 'burbuja', 'rua'].flatMap((skin) => ['light', 'dark'].map((mode) => [skin, mode])) : [];
/** the weights each family is loaded with (themes.css) */
const WEIGHTS = {
  'Abril Fatface': ['400'], Oswald: ['500', '600', '700'], Alegreya: ['400', '700', '800', '400i', '700i'], Fraunces: ['700', '900'],
  'Nunito Sans': ['400', '700', '800', '400i'], 'Baloo 2': ['600', '800'], Inter: ['400', '600', '700', '400i'], 'Space Grotesk': ['500', '700']
};
function letters(weights) {
  const out = new Set();
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    const el = n.parentElement;
    if (!n.data.trim() || !el.checkVisibility({ opacityProperty: true, visibilityProperty: true }) || el.closest('script, style, title, .vh')) continue;
    const cs = getComputedStyle(el), family = cs.fontFamily.split(',')[0].replace(/["']/g, ''), w = +cs.fontWeight, i = cs.fontStyle === 'italic';
    const say = `«${n.data.trim().slice(0, 30)}» (${el.tagName.toLowerCase()}.${el.className?.baseVal ?? el.className})`;
    if (!weights[family]) { if (!/^(ui-)?monospace$/.test(family)) out.add(`letter ${family} is not one of ours: ${say}`); }
    // bolder than what there is: the browser fattens it; and slanted, if there is no italic
    else {
      const has = weights[family];
      if (i && !has.some((x) => x.endsWith('i'))) out.add(`invented italic of ${family}: ${say}`);
      const top = Math.max(...has.filter((x) => x.endsWith('i') === i).map(parseFloat));
      if (w >= 600 && top < 600) out.add(`invented bold of ${family} ${w}${i ? ' italic' : ''}: ${say}`);
    }
    if (parseFloat(cs.fontSize) < 10.5 && !el.closest('.board, .mini, svg')) out.add(`${cs.fontSize} is too small: ${say}`);
  }
  return [...out];
}
/** screens that change something saved on the account: one size at a time, at the end */
const SHARED = new Set(['ajustes-musica']);

/** checks some screens at one size; returns what is wrong, in the order of SCREENS */
async function check([size, width, height], screens) {
  const problems = [];
  const pages = new Map();
  for (const who of new Set(screens.map(([, , , as]) => as ?? me))) {
    // a browser of its own for each size: the tabs of one browser share six connections to the server, and
    // every open game keeps one, so with several sizes at once a page could wait for ever
    const ctx = await (WITH_BARS.test(size) ? barred : browser).newContext({ viewport: { width, height }, locale: 'es-ES', storageState: await who.ctx.storageState() });
    const page = await ctx.newPage();
    if (process.env.LAYOUT_DARK) await page.emulateMedia({ colorScheme: 'dark' });
    pages.set(who, page);
  }
  const slow = [];
  for (const [screen, path, prepare, as] of screens) {
    const t0 = Date.now();
    const page = pages.get(as ?? me);
    await page.goto(`${BASE}${path}`);
    // not "networkidle": a game keeps a live connection open, so the network is never idle. A visible
    // heading (a game's name is in the bar above <main>), and in a game its tabs
    const late = (what) => (e) => console.error(`  (${size} ${screen}: ${what} not there: ${e.message.split('\n')[0]})`);
    // a game (/games/<public id>), not the new-game form nor the list of open rooms
    // nor a waiting room, nor a game watched from the panel: none of them has the history tab
    if (/^\/games\/(?!new(\?|$)|public$)[^/?]+/.test(path) && !path.endsWith('/stats') && ![`/games/${lobbyId}`, `/games/${botLobby.id}`, `/games/${berryLobby}`].includes(path) && !['espectador', 'partida-no-existe'].includes(screen)) await page.getByRole('tab', { name: /Historial/ }).waitFor({ timeout: 10000 }).catch(late('«Historial» tab'));
    else await page.locator('h1, main h2').filter({ visible: true }).first().waitFor({ timeout: 10000 }).catch(late('heading'));
    await page.waitForTimeout(400);
    // the advice of the practice game is what that screen is there to check: it stays
    if (screen !== 'practica') for (const label of ['Vale', 'Entendido', 'Ver el final']) {
      const b = page.getByRole('button', { name: label, exact: true });
      if (await b.isVisible().catch(() => false)) { await b.click().catch(() => {}); await page.waitForTimeout(300); }
    }
    if (prepare) await prepare(page);
    // a sheet still sliding in is measured where it will not stay, and reads as low contrast to axe
    await page.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running' || a.effect?.getComputedTiming().iterations === Infinity), null, { timeout: 5000 }).catch(() => {});
    const found = await page.evaluate(inspect);
    if (WITH_BARS.test(size)) found.push(...await page.evaluate(bars));
    // the screens new in this suite (auction, debt) also get the accessibility check, on a phone and a desktop
    if (AXE_SCREENS.has(screen) && (size === 'phone-375' || size === 'desktop-1280')) {
      const result = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
      for (const v of result.violations) found.push(`axe ${v.id}: ${v.nodes.map((n) => n.target.join(' ')).slice(0, 3).join(' | ')}`);
    }
    for (const [skin, mode] of LOOKS) {
      const dressed = await page.evaluate(([s, m]) => { const d = document.documentElement.dataset; if (d.look && m === 'light') return false; d.skin = s; d.mode = m; document.querySelectorAll('*').forEach((e) => { if (e.scrollTop) e.scrollTop = 0; }); /* axe leaves panels scrolled, with buttons under the bar */ return true; }, [skin, mode]);
      if (!dressed) continue; // in a game of the BoyBerry it is always night
      await page.evaluate(() => document.fonts.ready);
      await page.waitForTimeout(350); // the colours change little by little
      const say = (f) => `[${skin} ${mode}] ${f}`;
      if (mode === (LOOKED.has(screen) ? 'dark' : 'light')) found.push(...[...await page.evaluate(inspect), ...await page.evaluate(letters, WEIGHTS)].map(say));
      const seen = await new AxeBuilder({ page }).withRules(['color-contrast']).analyze();
      for (const v of seen.violations) found.push(...v.nodes.slice(0, 4).map((n) => say(`contrast: ${n.target.join(' ')}: ${n.any[0]?.data?.contrastRatio} ${n.any[0]?.data?.fgColor} on ${n.any[0]?.data?.bgColor}`)));
      if (process.env.LAYOUT_SHOTS) await page.screenshot({ path: `${SHOTS}/theme-${screen}-${size}-${skin}-${mode}.png` }).catch(() => {});
    }
    // LAYOUT_SHOTS=1: a picture of every screen, to review by eye
    if (process.env.LAYOUT_SHOTS) await page.screenshot({ path: `${SHOTS}/look-${screen}-${size}${process.env.LAYOUT_DARK ? '-dark' : ''}.png`, fullPage: true }).catch(() => {});
    if (found.length) {
      problems.push(...found.map((f) => `${size} ${screen}: ${f}`));
      await page.screenshot({ path: `${SHOTS}/layout-${screen}-${size}.png`, fullPage: true }).catch(() => {});
    }
    slow.push([Date.now() - t0, screen]);
  }
  for (const page of pages.values()) await page.context().close();
  if (process.env.LAYOUT_TIMES) console.error(`  (${size}: ${slow.sort((a, b) => b[0] - a[0]).map(([ms, s]) => `${s} ${(ms / 1000).toFixed(1)}`).join(', ')})`);
  return problems;
}

const sizes = SIZES.filter(([s]) => !ONLY || ONLY.includes(s));
const unknown = (ONLY ?? []).filter((s) => !SIZES.some(([n]) => n === s));
if (unknown.length) throw new Error(`unknown LAYOUT_SIZES: ${unknown.join(', ')}`);
const wanted = (screen) => !ONLY_SCREENS || ONLY_SCREENS.includes(screen);
const LIMIT = Math.max(1, Number(process.env.LAYOUT_CONCURRENCY) || 3);
const started = Date.now();
const results = new Map(sizes.map(([s]) => [s, []]));
// first everything that only reads, several sizes at once...
{
  // with every theme each size takes long: in two halves, at once
  const parts = LOOKS.length || PARTS > 1 ? 2 : 1;
  // the two sizes with the accessibility check take the longest: first, one on each computer
  const slow = (s) => s === 'phone-375' || s === 'desktop-1280';
  const queue = [...sizes].sort((a, b) => slow(b[0]) - slow(a[0])).flatMap((s) => Array.from({ length: parts }, (_, i) => [...s, i])).filter((_, i) => i % PARTS === PART - 1);
  const worker = async () => {
    for (let s = queue.shift(); s; s = queue.shift()) {
      const t = Date.now();
      results.get(s[0]).push(...await check(s, SCREENS.filter(([n]) => !SHARED.has(n) && wanted(n)).filter((_, i) => i % parts === s[3])));
      console.error(`  (${s[0]} checked in ${Math.round((Date.now() - t) / 1000)} s)`);
    }
  };
  await Promise.all(Array.from({ length: Math.min(LIMIT, queue.length) }, worker));
}
// ...then what changes the account, one size after another
for (const s of sizes.filter((_, i) => i % PARTS === PART - 1)) results.get(s[0]).push(...await check(s, SCREENS.filter(([n]) => SHARED.has(n) && wanted(n))));
// #266: the chat's keyboard help (Intro sends) only with a fine pointer and hover; the sizes above are
// all a desktop browser, so a touch phone gets a look of its own, signed in as the same person
const keyProblems = [];
if (PART === 1) for (const [where, options] of [['desktop', { viewport: { width: 1280, height: 900 } }], ['touch phone', devices['Pixel 7']]]) {
  const ctx = await browser.newContext({ ...options, locale: 'es-ES', storageState: await me.ctx.storageState() });
  const page = await ctx.newPage();
  await page.goto(`${BASE}/games/${gid}`);
  await page.getByRole('tab', { name: /Historial/ }).waitFor({ timeout: 10000 }).catch(() => {});
  await page.waitForTimeout(400);
  for (const label of ['Vale', 'Entendido']) {
    const b = page.getByRole('button', { name: label, exact: true });
    if (await b.isVisible().catch(() => false)) { await b.click().catch(() => {}); await page.waitForTimeout(300); }
  }
  await tabTo('Chat')(page);
  const help = await page.locator('#wall-help').innerText().catch(() => '');
  const keys = help.includes('Intro para enviar');
  if (!help.includes('caracteres')) keyProblems.push(`${where} partida-chat: no help under the box`);
  else if (keys !== (where === 'desktop')) keyProblems.push(`${where} partida-chat: keyboard help ${keys ? 'shown' : 'missing'} (#266)`);
  await ctx.close();
}
await browser.close();
await barred.close();
const problems = [...keyProblems];
for (const [size, width, height] of sizes) {
  const mine = results.get(size);
  problems.push(...mine);
  console.log(`${mine.length ? '·' : '✓'} ${size} (${width}×${height})${PARTS > 1 ? `, part ${PART} of ${PARTS}` : ''}`);
}
console.error(`  (${sizes.length} sizes in ${Math.round((Date.now() - started) / 1000)} s, ${LIMIT} at a time)`);
if (problems.length) {
  console.error(`\n${problems.length} layout problems:\n` + problems.map((p) => '  ' + p).join('\n'));
  process.exit(1);
}
console.log('LAYOUT GOOD');
