// End-to-end smoke test against the docker compose stack.
//   docker compose up -d && node e2e/smoke.mjs
// Needs: playwright (npx playwright install chromium) and `docker compose` for invitations / DB tweaks.
import { execSync } from 'node:child_process';
import { chromium, devices } from 'playwright';

const BASE = process.env.BASE_URL ?? 'http://localhost:8080/casina';
const SHOTS = process.env.SHOTS_DIR ?? 'e2e/screenshots';
const sh = (cmd) => execSync(cmd, { encoding: 'utf8' });
const invite = () => sh('docker compose exec -T backend python -m casina_api.cli create-invite').match(/Code: (\S+)/)[1];
const sql = (q) => sh(`docker compose exec -T mariadb mariadb -ucasina -p"$\{MARIADB_PASSWORD:-casina-dev-password\}" casina -N -e "${q}"`);
const assert = (cond, msg) => { if (!cond) throw new Error('ASSERTION FAILED: ' + msg); };
const log = (msg) => console.log('✓ ' + msg);

sql('DELETE FROM rate_limit_hits'); // the test registers many accounts from one IP
const browser = await chromium.launch();
const stamp = Date.now();

async function newPlayer(name, device) {
  const ctx = await browser.newContext({ ...(device ? devices[device] : { viewport: { width: 1280, height: 900 } }), locale: 'es-ES' });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => console.error(`[${name}] page error:`, e.message));
  await page.goto(`${BASE}/invite/${invite()}`);
  await page.getByLabel('Nombre visible').fill(name);
  await page.getByLabel('Correo electrónico').fill(`${name.toLowerCase()}.${stamp}@example.com`);
  await page.getByLabel('Contraseña').fill('una frase bastante larga');
  await page.getByRole('checkbox').check();
  await page.getByRole('button', { name: 'Crear cuenta' }).click();
  await page.waitForURL(/\/welcome/);
  await page.getByRole('button', { name: /Ir a mis partidas|Seguir sin instalar/ }).click();
  await page.waitForURL(new RegExp(`${BASE}/?$`));
  return { name, ctx, page };
}

/** close overlays that may pop up (card drawn, "while you were away") and wait until none is left */
async function dismiss(page) {
  // wait for dice/moves/cards animations to finish
  await page.locator('.layout[data-animating="false"]').waitFor({ timeout: 20000 }).catch(() => {});
  for (let i = 0; i < 12; i++) {
    let closed = false;
    for (const label of ['Vale', 'Entendido']) {
      const b = page.getByRole('button', { name: label, exact: true });
      if (await b.isVisible().catch(() => false)) {
        await b.click().catch(() => {});
        closed = true;
      }
    }
    if (!closed && !(await page.locator('[role=dialog]').count())) return;
    await page.waitForTimeout(400);
  }
}

async function open(p, url) {
  await p.page.goto(url);
  await p.page.getByRole('tab', { name: 'Historial' }).waitFor();
  await p.page.waitForTimeout(300);
  await dismiss(p.page);
}

const ana = await newPlayer('Ana', 'iPhone 13');
const bea = await newPlayer('Bea');
const cris = await newPlayer('Cris', 'Pixel 7');
log('3 accounts registered through invitations');

await ana.page.getByRole('link', { name: /Nueva partida/ }).click();
await ana.page.getByLabel('Nombre de la partida').fill('Partida E2E');
await ana.page.getByRole('button', { name: 'Crear partida' }).click();
await ana.page.waitForURL(/\/games\/(?!new$)[\w-]+$/);
const gameUrl = ana.page.url();
for (const p of [bea, cris]) {
  await p.page.goto(gameUrl);
  await p.page.getByRole('button', { name: 'Unirme' }).click();
  await p.page.getByText('Esperando a que quien creó').waitFor();
}
await ana.page.reload();
await ana.page.getByRole('button', { name: 'Empezar partida' }).click();
await ana.page.getByRole('tab', { name: 'Historial' }).waitFor();
log('game created, joined and started');

const players = [ana, bea, cris];
async function whoseTurn() {
  for (const p of players) {
    await open(p, gameUrl);
    if (await p.page.locator('.actions').count()) return p;
  }
  throw new Error('nobody has the turn');
}

/** play one turn; `auction` = send the first free property to auction instead of buying it */
async function playTurn(p, { auction = false } = {}) {
  let auctioned = false;
  for (let step = 0; step < 12; step++) {
    await dismiss(p.page);
    const buy = p.page.getByRole('button', { name: /^Comprar · / });
    const sale = p.page.getByRole('button', { name: 'Que se subaste' });
    const roll = p.page.getByRole('button', { name: /Tirar los dados|Tira otra vez/ });
    const end = p.page.getByRole('button', { name: /Terminar turno/ });
    const bank = p.page.getByRole('button', { name: 'Que lo haga el banco' });
    if (await bank.isVisible()) await bank.click();
    else if (await sale.isVisible() && (auction || !(await buy.isEnabled()))) { await sale.click(); auctioned = true; }
    else if (await buy.isVisible() && await buy.isEnabled()) await buy.click();
    else if (await roll.isVisible()) await roll.click();
    else if (await end.isVisible()) { await end.click(); break; }
    await p.page.waitForTimeout(1800); // animations: dice, hops, cards
  }
  return auctioned;
}

let auctionOpened = false;
for (let turn = 1; turn <= 4; turn++) {
  const p = await whoseTurn();
  const opened = await playTurn(p, { auction: !auctionOpened });
  auctionOpened ||= opened;
  if (turn === 1) await p.page.screenshot({ path: `${SHOTS}/turn-${p.name}.png`, fullPage: true });
  log(`turn ${turn} played by ${p.name}${opened ? ' (sent a property to auction)' : ''}`);
}

// ---------------------------------------------------------------- sealed auction
if (auctionOpened) {
  for (const [p, action] of [[bea, 'bid'], [cris, 'bid'], [ana, 'pass']]) {
    await open(p, gameUrl);
    const card = p.page.locator('.auction').first();
    if (!(await card.count())) continue; // already closed
    await card.getByRole('button', { name: /Tu puja|Cambiar mi puja/ }).click();
    if (action === 'bid') await card.getByRole('button', { name: /^Pujar / }).click();
    else await card.getByRole('button', { name: 'Pasar' }).click();
    await p.page.waitForTimeout(800);
  }
  await open(bea, gameUrl);
  await bea.page.getByRole('tab', { name: 'Historial' }).click();
  const hist = await bea.page.locator('.history').innerText();
  assert(/subasta/.test(hist), 'auction appears in history');
  log('sealed auction: bids placed and resolved early when everyone answered');
} else {
  console.log('… no free property came up for auction in these turns (dice), skipping auction check');
}

// ---------------------------------------------------------------- trade offer
await open(ana, gameUrl);
await ana.page.getByRole('tab', { name: 'Tratos' }).click();
await ana.page.getByRole('button', { name: /Proponer intercambio/ }).click();
await ana.page.getByLabel('Con quién').selectOption({ label: 'Bea' });
await ana.page.locator('fieldset').first().getByLabel('Pesetas').fill('50');
await ana.page.getByLabel('Nota (opcional)').fill('Para un café');
await ana.page.getByRole('button', { name: 'Enviar oferta' }).click();
await ana.page.getByText('Oferta enviada').waitFor();
await open(bea, gameUrl);
await bea.page.getByRole('tab', { name: /Tratos/ }).click();
await bea.page.getByText('«Para un café»').waitFor();
await bea.page.getByRole('button', { name: 'Aceptar' }).click();
await bea.page.getByText('¡Intercambio hecho!').waitFor();
await bea.page.getByRole('tab', { name: 'Historial' }).click();
assert((await bea.page.locator('.history').innerText()).includes('Intercambiaste con Ana'), 'personalised trade in history');
log('trade offer proposed by Ana and accepted by Bea');

// personalised, past-tense history
await open(ana, gameUrl);
await ana.page.getByRole('tab', { name: 'Historial' }).click();
const anaHist = await ana.page.locator('.history').innerText();
assert(/Sacaste \d y \d/.test(anaHist) || /Intercambiaste/.test(anaHist), 'history in second person for me');
log('history is personalised ("Sacaste…", "Intercambiaste…")');

// ---------------------------------------------------------------- timeout → auto-play
const before = sql('SELECT turn_number FROM games ORDER BY id DESC LIMIT 1').trim();
sql('UPDATE games SET turn_deadline = UTC_TIMESTAMP() - INTERVAL 1 MINUTE ORDER BY id DESC LIMIT 1');
let after = before;
for (let i = 0; i < 25 && after === before; i++) {
  await new Promise((r) => setTimeout(r, 1000));
  after = sql('SELECT turn_number FROM games ORDER BY id DESC LIMIT 1').trim();
}
assert(after !== before, 'worker auto-played the expired turn');
log('expired turn auto-played by the worker');

// ---------------------------------------------------------------- themes, 3D and language
const themes = [['Ría', 'ria'], ['Minimal', 'minimal'], ['Moderno', 'moderno'], ['Tradicional', 'tradicional']];
for (const [label, key] of themes) {
  for (const p of [ana, bea]) {
    await p.page.goto(`${BASE}/profile`);
    await p.page.getByRole('radio', { name: new RegExp(label) }).click();
    await open(p, gameUrl);
    const skin = await p.page.evaluate(() => document.documentElement.dataset.skin);
    assert(skin === key, `theme ${key} applied`);
    await p.page.screenshot({ path: `${SHOTS}/theme-${key}-${p === ana ? 'mobile' : 'desktop'}.png`, fullPage: p === ana });
  }
}
log('four themes applied and captured (mobile and desktop)');

await bea.page.goto(`${BASE}/profile`);
await bea.page.getByRole('radio', { name: /Moderno/ }).click();
await bea.page.getByLabel('Tablero en 3D').check();
await open(bea, gameUrl);
assert((await bea.page.evaluate(() => document.documentElement.dataset.view)) === '3d', '3D view on');
await bea.page.screenshot({ path: `${SHOTS}/theme-moderno-3d-desktop.png` });
log('3D board view');

await cris.page.goto(`${BASE}/profile`);
await cris.page.getByRole('heading', { name: 'Tu perfil' }).waitFor();
await cris.page.waitForTimeout(800);
await cris.page.getByLabel('Idioma').selectOption('gl');
await cris.page.waitForFunction(() => document.querySelector('select')?.value === 'gl');
await cris.page.getByRole('button', { name: 'Guardar' }).first().click();
await cris.page.getByText('Gardado.').waitFor().catch(async (e) => { await cris.page.screenshot({ path: `${SHOTS}/fail-profile.png`, fullPage: true }); throw e; });
await open(cris, gameUrl);
await cris.page.getByRole('tab', { name: 'Historial' }).click();
assert((await cris.page.locator('.history').innerText()).includes('Quenda de'), 'history in Galician');
log('language switched to Galician');

await browser.close();
console.log('ALL GOOD');
