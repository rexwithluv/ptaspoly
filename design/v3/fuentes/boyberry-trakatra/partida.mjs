/* Salir de Cruising y encontrarse con Trakatrá, en una partida de verdad. Se pega detrás de los ayudantes, como boyberry-entero/partida.mjs. */
const J = await begin(await make({})), Jo = J.turn === ana ? bea : ana, T = J.turn, W = { width: 1440, height: 1000 };
await set(T, J.id, { players: { [J.mine]: { position: 26, cash: 640 } }, properties: { s15: { owner: J.theirs, level: 5 }, s16: { owner: J.theirs, level: 4 }, s17: { owner: J.theirs, level: 4 }, s03: { owner: J.mine, level: 2 }, s04: { owner: J.mine, level: 2 }, s05: { owner: J.mine, level: 3 } } });
await api(T, 'POST', '/test/dice', { rolls: [[1, 3], [1, 3], [2, 2]] });
await does(T, J.id, 'roll', 'end_turn'); await does(Jo, J.id, 'roll', 'end_turn');
await api(T, 'POST', '/test/encounter', { tip: 200, drink: true });
await T.page.setViewportSize(W); await open(T, J.id);
await T.page.getByRole('button', { name: /Tirar/ }).first().click();
const d = T.page.getByRole('dialog', { name: /Trakatr/ }); await d.waitFor({ timeout: 20000 }); await T.page.waitForTimeout(1200); await shot(T, 'encuentro');
await d.getByRole('button').click(); await T.page.waitForTimeout(1500); await dismiss(T.page); await shot(T, 'tablero');
await T.page.locator('.board').first().screenshot({ path: `${SHOTS}/solo-tablero.png` });
await browser.close();
