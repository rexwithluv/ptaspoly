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

sql('DELETE FROM rate_limit_hits'); // the test registers many accounts from one IP
const browser = await chromium.launch();
const stamp = Date.now();

async function newPlayer(name, device) {
  const ctx = await browser.newContext({ ...(device ? devices[device] : { viewport: { width: 1280, height: 860 } }), locale: 'es-ES' });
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

const ana = await newPlayer('Ana', 'iPhone 13');
const bea = await newPlayer('Bea');
const cris = await newPlayer('Cris', 'Pixel 7');
console.log('✓ 3 accounts registered through invitations');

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
console.log('✓ game created, joined and started');

const players = [ana, bea, cris];
async function whoseTurn() {
  for (const p of players) {
    await p.page.goto(gameUrl);
    await p.page.getByRole('tab', { name: 'Historial' }).waitFor();
    if (await p.page.locator('.actions').count()) return p;
  }
  throw new Error('nobody has the turn');
}

for (let turn = 1; turn <= 4; turn++) {
  const p = await whoseTurn();
  for (let step = 0; step < 8; step++) {
    const buy = p.page.getByRole('button', { name: /^Comprar / });
    const roll = p.page.getByRole('button', { name: /Tirar|Tira otra vez/ });
    const end = p.page.getByRole('button', { name: /Terminar turno/ });
    if (await buy.isVisible() && await buy.isEnabled()) await buy.click();
    else if (await roll.isVisible()) await roll.click();
    else if (await end.isVisible()) { await end.click(); break; }
    else if (await p.page.getByRole('button', { name: 'No comprar' }).isVisible()) await p.page.getByRole('button', { name: 'No comprar' }).click();
    await p.page.waitForTimeout(400);
  }
  if (turn === 1) await p.page.screenshot({ path: `${SHOTS}/turn-${p.name}.png`, fullPage: true });
  console.log(`✓ turn ${turn} played by ${p.name}`);
}

// history shows purchases / moves
await bea.page.goto(gameUrl);
await bea.page.getByRole('tab', { name: 'Historial' }).click();
const history = await bea.page.locator('.history').innerText();
assert(/saca \d y \d/.test(history), 'history contains dice rolls');
console.log('✓ history visible to everyone');

// timeout: expire the current turn and let the worker auto-play it
const before = sql("SELECT turn_number FROM games ORDER BY id DESC LIMIT 1").trim();
sql("UPDATE games SET turn_deadline = UTC_TIMESTAMP() - INTERVAL 1 MINUTE ORDER BY id DESC LIMIT 1");
let after = before;
for (let i = 0; i < 20 && after === before; i++) {
  await new Promise((r) => setTimeout(r, 1000));
  after = sql("SELECT turn_number FROM games ORDER BY id DESC LIMIT 1").trim();
}
assert(after !== before, 'worker auto-played the expired turn');
await bea.page.reload();
await bea.page.getByRole('tab', { name: 'Historial' }).click();
assert((await bea.page.locator('.history').innerText()).includes('piloto automático'), 'auto turn in history');
console.log('✓ expired turn auto-played by the worker');

// language switch es -> gl, saved on the account
await cris.page.goto(`${BASE}/profile`);
await cris.page.getByLabel('Idioma').selectOption('gl');
await cris.page.getByRole('button', { name: 'Guardar' }).first().click();
await cris.page.getByText('Gardado.').waitFor();
await cris.page.goto(gameUrl);
await cris.page.getByRole('tab', { name: 'Historial' }).click();
assert((await cris.page.locator('.history').innerText()).includes('Quenda de'), 'history in Galician');
console.log('✓ language switched to Galician');

await ana.page.goto(gameUrl);
await ana.page.waitForTimeout(500);
await ana.page.screenshot({ path: `${SHOTS}/board-mobile.png`, fullPage: true });
await bea.page.goto(gameUrl);
await bea.page.getByRole('tab', { name: 'Historial' }).click();
await bea.page.waitForTimeout(500);
await bea.page.screenshot({ path: `${SHOTS}/board-desktop.png` });
await browser.close();
console.log('ALL GOOD');
