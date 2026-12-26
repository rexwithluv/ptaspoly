/* La partida del BoyBerry de verdad, paso a paso. Se pega detrás de los ayudantes de e2e/scenarios.mjs (hasta «2 accounts registered»):
   sed '/^log(.2 accounts registered/q' e2e/scenarios.mjs | cat - design/v3/fuentes/boyberry-entero/partida.mjs > e2e/zz-bb.mjs && node e2e/zz-bb.mjs */
const PHONE = { width: 390, height: 844 };
const shot = async (p, name) => { await p.page.waitForTimeout(500); await p.page.screenshot({ path: `${SHOTS}/${name}.png` }); log(name); };
const step = async (name, fn) => { try { await fn(); } catch (e) { console.log(`✗ ${name}: ${e.message.split('\n')[0]}`); await ana.page.screenshot({ path: `${SHOTS}/x-${name}.png` }); } };
for (const p of [ana, bea]) { await p.page.addInitScript(() => { const s = document.createElement('style'); s.textContent = '.toast,.toasts,.push-notice,.seasonal{display:none!important}'; document.addEventListener('DOMContentLoaded', () => document.head.append(s)); }); await p.page.setViewportSize(PHONE); }
const make = async (rules) => {
  const { id } = await api(ana, 'POST', '/games', { name: 'Noche en el BoyBerry', board_id: 'boyberry', settings: { rules } });
  return id;
};
const begin = async (id) => {
  await api(bea, 'POST', `/games/${id}/join`, {});
  const g = await api(ana, 'POST', `/games/${id}/start`), me = g.participants.find((x) => x.name === 'Ana').engine_id, other = g.participants.find((x) => x.name === 'Bea').engine_id;
  const turn = g.my_turn ? ana : bea, mine = turn === ana ? me : other, theirs = turn === ana ? other : me;
  return { id, turn, mine, theirs };
};
const does = async (p, id, ...types) => { for (const type of types) { const g = await api(p, 'GET', `/games/${id}`); await api(p, 'POST', `/games/${id}/actions`, { type, version: g.version }); } };
const set = (p, id, body) => api(p, 'POST', `/test/games/${id}/state`, body);
const roll = async (p, id, a, b) => { await api(p, 'POST', '/test/dice', { rolls: [[a, b]] }); await open(p, id); await p.page.getByRole('button', { name: 'Tirar los dados' }).first().click(); };

let id;
await step('elegir', async () => {
  await ana.page.goto(`${BASE}/games/new?board=boyberry`); await ana.page.getByRole('radio', { name: /^BoyBerry/ }).waitFor({ state: 'attached' });
  await ana.page.getByText('BoyBerry').first().scrollIntoViewIfNeeded(); await shot(ana, '01-elegir');
});
id = await make({ streetlights: true, streetlights_anytime: true, divine_pardon: true });
await step('sala', async () => {
  await bea.page.goto(`${BASE}/games/${id}`); await bea.page.getByText('Humor de adultos').first().waitFor(); await shot(bea, '02-aviso');
  await ana.page.goto(`${BASE}/games/${id}`); await ana.page.getByRole('button', { name: /^Cambiar ficha/ }).click(); await ana.page.getByRole('dialog', { name: 'Elige tu ficha' }).waitFor(); await shot(ana, '03-ficha');
});
const G = await begin(id), A1 = G.turn;
await step('comprar', async () => { await roll(A1, id, 1, 2); await dismiss(A1.page); await A1.page.getByRole('button', { name: /^Comprar/ }).first().waitFor(); await shot(A1, '04-comprar'); });
await step('subasta', async () => { await A1.page.getByRole('button', { name: 'Que se subaste' }).first().click(); await A1.page.waitForTimeout(800); const ok = A1.page.getByRole('alertdialog').getByRole('button').last(); if (await ok.isVisible().catch(() => false)) await ok.click(); await dismiss(A1.page); await shot(A1, '05-subasta'); });
// una partida ya avanzada, con casiñas y gloryholes
const M = await begin(await make({ streetlights: true, streetlights_anytime: true })), T = M.turn;
await set(T, M.id, {
  players: { [M.mine]: { cash: 1240, position: 27 }, [M.theirs]: { cash: 860, position: 14 } },
  properties: { s15: { owner: M.mine, level: 5 }, s16: { owner: M.mine, level: 4 }, s17: { owner: M.mine, level: 4 }, s03: { owner: M.mine, level: 2 }, s04: { owner: M.mine, level: 2 }, s05: { owner: M.mine, level: 3 }, t01: { owner: M.mine }, u01: { owner: M.mine },
    s06: { owner: M.theirs, level: 1 }, s07: { owner: M.theirs, level: 1 }, s08: { owner: M.theirs, level: 2 }, s21: { owner: M.theirs }, s22: { owner: M.theirs }, t04: { owner: M.theirs }, u02: { owner: M.theirs } }
});
await step('tablero', async () => {
  await open(T, M.id); await shot(T, '06-tablero-movil');
  await T.page.setViewportSize({ width: 1440, height: 1000 }); await open(T, M.id); await shot(T, '00-tablero-ordenador'); await T.page.setViewportSize(PHONE);
});
await step('escritura', async () => { await open(T, M.id); await T.page.getByRole('button', { name: /^(C\. doble|Cabina doble)/ }).first().click(); await T.page.getByRole('dialog').waitFor(); await shot(T, '07-escritura'); });
await step('bajar', async () => { await open(T, M.id); await T.page.getByRole('button', { name: 'Bajar al cuarto oscuro' }).click(); await T.page.getByRole('alertdialog').waitFor(); await shot(T, '08-bajar'); await T.page.getByRole('alertdialog').getByRole('button').first().click(); });
await step('casilla', async () => { await open(T, M.id); await T.page.getByRole('button', { name: /^Cruising/ }).first().click(); await T.page.getByRole('dialog').waitFor(); await shot(T, '09-cruising-casilla'); });
// de Cruising: caer en ¡APAGÓN!, y el turno siguiente
const J = await begin(await make({})), Jo = J.turn === ana ? bea : ana;
await step('salir', async () => {
  await set(J.turn, J.id, { players: { [J.mine]: { position: 26 } } }); await api(J.turn, 'POST', '/test/dice', { rolls: [[1, 3], [1, 3]] });
  await does(J.turn, J.id, 'roll', 'end_turn'); await does(Jo, J.id, 'roll', 'end_turn');
  await open(J.turn, J.id); await J.turn.page.getByText('Estás de Cruising').first().scrollIntoViewIfNeeded(); await shot(J.turn, '10-de-cruising');
  await J.turn.page.getByRole('tab', { name: 'Historial' }).click(); await shot(J.turn, '11-historial');
});
// una carta, al caer en Guiño
const K = await begin(await make({}));
await step('carta', async () => { await set(K.turn, K.id, { players: { [K.mine]: { position: 4 } } }); await roll(K.turn, K.id, 1, 2); await K.turn.page.locator('.front p').waitFor({ timeout: 15000 }); await K.turn.page.waitForTimeout(1500); await shot(K.turn, '14-carta'); });
// el final
await step('final', async () => { const o = M.turn === ana ? bea : ana; await does(o, M.id, 'resign'); await open(M.turn, M.id); await shot(M.turn, '15-final'); });
// rezar
const R = await begin(await make({ divine_pardon: true, prayer_at_once_for_two: false }));
await step('rezar', async () => {
  await set(R.turn, R.id, { players: { [R.mine]: { cash: 10, position: 0 } } }); await roll(R.turn, R.id, 1, 3); await dismiss(R.turn.page);
  const c = R.turn.page.getByRole('region', { name: 'Perdón divino' }); await c.waitFor({ timeout: 15000 }); await c.scrollIntoViewIfNeeded(); await shot(R.turn, '12-confesion');
  for (let n = 0; n < 3; n++) await c.locator('button.option').first().click();
  await c.getByRole('button', { name: /^Rezar/ }).click(); await R.turn.page.getByRole('heading', { name: /rezando/ }).waitFor({ timeout: 15000 }); await R.turn.page.getByRole('heading', { name: /rezando/ }).scrollIntoViewIfNeeded(); await shot(R.turn, '13-rezando');
});
// el encuentro con Trakatrá al salir de Cruising, y el cubata junto a la ficha
const E = await begin(await make({})), Eo = E.turn === ana ? bea : ana;
await step('encuentro', async () => {
  await set(E.turn, E.id, { players: { [E.mine]: { position: 26 } } }); await api(E.turn, 'POST', '/test/dice', { rolls: [[1, 3], [1, 3], [2, 2]] });
  await does(E.turn, E.id, 'roll', 'end_turn'); await does(Eo, E.id, 'roll', 'end_turn'); await api(E.turn, 'POST', '/test/encounter', { tip: 200, drink: true });
  await open(E.turn, E.id); await E.turn.page.getByRole('button', { name: /Tirar/ }).first().click();
  const d = E.turn.page.getByRole('dialog', { name: /Trakatr/ }); await d.waitFor({ timeout: 20000 }); await E.turn.page.waitForTimeout(1000); await shot(E.turn, '16-encuentro');
  await d.getByRole('button').click(); await dismiss(E.turn.page); await shot(E.turn, '17-cubata');
});
await browser.close();
