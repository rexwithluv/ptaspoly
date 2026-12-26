// Screenshot tour: one picture of every screen, on a phone and on a desktop, to review the
// interface by eye. The only thing it asserts is that it could get to every screen: a button that is no
// longer there is said, and fails (it used to wait half a minute for it and picture the wrong screen). Needs the stack with PTASPOLY_TEST_MODE=true:
//   PTASPOLY_TEST_MODE=true docker compose up -d && node e2e/screens.mjs
// Pictures go to $SHOTS_DIR (default e2e/screens), named NN-screen-{phone,desktop}.png.
import { execSync } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { chromium, devices } from 'playwright';

const BASE = process.env.BASE_URL ?? 'http://localhost:8080';
const API = `${new URL(BASE).pathname.replace(/\/$/, '')}/api`;
const SHOTS = process.env.SHOTS_DIR ?? 'e2e/screens';
mkdirSync(SHOTS, { recursive: true });
const sh = (cmd) => execSync(cmd, { encoding: 'utf8' });
const invite = () => sh('docker compose exec -T backend python -m ptaspoly_api.cli create-invite').match(/Code: (\S+)/)[1];
const sql = (q) => sh(`docker compose exec -T mariadb mariadb -uptaspoly -p"$\{MARIADB_PASSWORD:-ptaspoly-dev-password\}" ptaspoly -N -e "${q}"`);
const stamp = Date.now();
const PASSWORD = 'una frase bastante larga';
sql('DELETE FROM rate_limit_hits');
const browser = await chromium.launch();
const DEVICES = { phone: { ...devices['iPhone 13'] }, desktop: { viewport: { width: 1280, height: 900 } } };

const done = [], missed = [];
/** presses something that has to be there; if it is not, it is said at the end */
async function press(locator, what) {
  await locator.click({ timeout: 6000 }).catch((e) => { missed.push(`${what}: ${e.message.split('\n')[0]}`); console.error(`· ${what} is not there`); });
}
const SIGNED_OUT = 13; // screens without an account: they go at the same time as the rest, with the first numbers
let n = SIGNED_OUT;
/** picture of what each page shows now (both devices of one person, or any list of pages) */
async function shot(name, pages, number = ++n) {
  const id = String(number).padStart(2, '0');
  // the phone and the desktop are separate browsers: both settle and are pictured at the same time
  await Promise.all(Object.entries(pages).map(async ([device, page]) => {
    await settle(page);
    await page.screenshot({ path: `${SHOTS}/${id}-${name}-${device}.png`, fullPage: true, animations: 'disabled' }).catch((e) => console.error(name, e.message));
  }));
  done.push(`${id}-${name}`);
  console.log(`📸 ${id} ${name}`);
}

async function settle(page) {
  await page.locator('.layout[data-animating="true"]').waitFor({ state: 'detached', timeout: 15000 }).catch(() => {});
  await page.waitForFunction(() => !document.querySelector('.float'), null, { timeout: 5000 }).catch(() => {});
  await page.waitForTimeout(400);
}

async function context(device) {
  const ctx = await browser.newContext({ ...DEVICES[device], locale: 'es-ES' });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => console.error(`[${device}] page error:`, e.message));
  return page;
}

/** a person with a phone and a desktop, both signed in */
async function person(name, onWelcome) {
  const desktop = await context('desktop');
  const phone = await context('phone');
  await desktop.goto(`${BASE}/invite/${invite()}`);
  await desktop.getByLabel('Nombre visible').fill(name);
  await desktop.getByLabel('Correo electrónico').fill(`${name.toLowerCase()}.screens.${stamp}@example.com`);
  await desktop.getByLabel('Contraseña').fill(PASSWORD);
  await desktop.getByRole('radio', { name: /En femenino/ }).check();
  for (const box of await desktop.getByRole('checkbox').all()) await box.check(); // terms and 18+
  await desktop.getByRole('button', { name: 'Crear cuenta' }).click();
  await desktop.waitForURL(/\/welcome/);
  await phone.goto(`${BASE}/login`);
  await phone.getByLabel('Correo electrónico').fill(`${name.toLowerCase()}.screens.${stamp}@example.com`);
  await phone.getByLabel('Contraseña').fill(PASSWORD);
  await phone.getByRole('button', { name: 'Entrar', exact: true }).click();
  await phone.waitForURL(new RegExp(`${BASE}/?$`));
  // the welcome screen shows once per device; this one has seen it
  await phone.evaluate(() => localStorage.setItem('ptaspoly.onboarding', 'done'));
  const p = { name, desktop, phone, pages: { phone, desktop } };
  if (onWelcome) {
    await phone.goto(`${BASE}/welcome`);
    await onWelcome(p);
  }
  await desktop.locator('.practice').getByRole('button', { name: 'Ahora no' }).click();
  await desktop.waitForURL(new RegExp(`${BASE}/?$`));
  return p;
}

async function api(page, method, path, body) {
  const res = await page.evaluate(async ([url, method, body]) => {
    const r = await fetch(url, {
      method, credentials: 'same-origin',
      headers: { 'X-Requested-With': 'ptaspoly', ...(body ? { 'Content-Type': 'application/json' } : {}) },
      body: body ? JSON.stringify(body) : undefined
    });
    const text = await r.text();
    return { status: r.status, body: text ? JSON.parse(text) : null };
  }, [`${API}${path}`, method, body ?? null]);
  if (res.status >= 300) throw new Error(`${method} ${path} -> ${res.status} ${JSON.stringify(res.body)}`);
  return res.body;
}

async function goto(p, path) {
  await Promise.all(Object.values(p.pages).map(async (page) => {
    await page.goto(`${BASE}${path}`);
    await page.waitForLoadState('networkidle').catch(() => {});
  }));
}

/** close card / "while you were away" overlays */
async function dismiss(page) {
  for (let i = 0; i < 10; i++) {
    let closed = false;
    for (const label of ['Vale', 'Entendido', 'Ver el final']) {
      const b = page.getByRole('button', { name: label, exact: true });
      if (await b.isVisible().catch(() => false)) { await b.click().catch(() => {}); closed = true; }
    }
    if (!closed) return;
    await page.waitForTimeout(400);
  }
}

async function openGame(p, gid, { keepOverlays = false } = {}) {
  await goto(p, `/games/${gid}`);
  await Promise.all(Object.values(p.pages).map(async (page) => {
    await page.getByRole('tab', { name: 'Historial' }).waitFor({ timeout: 15000 }).catch(() => {});
    await settle(page);
    if (!keepOverlays) await dismiss(page);
  }));
}

async function tab(p, label) {
  for (const [device, page] of Object.entries(p.pages)) {
    await page.keyboard.press('Escape').catch(() => {}); // a sheet left open from the last one
    const t = page.getByRole('tab', { name: new RegExp(label) });
    // on a phone «Jugadoras» is the money under the board, which opens the detail (#151)
    if (label === 'Jugadoras' && device === 'phone') {
      await press(page.getByRole('tab', { name: /^Tablero/ }), 'phone: Tablero');
      await press(page.locator('button.strip'), 'phone: the money under the board');
    } else await press(t, `${device}: ${label}`);
  }
}

/** the player whose turn it is acts on the desktop, then both of their screens reload */
async function act(p, gid, button) {
  await p.desktop.getByRole('button', { name: button }).first().click();
  await p.desktop.locator('.layout[data-animating="true"]').waitFor({ timeout: 4000 }).catch(() => {});
  await settle(p.desktop);
  await dismiss(p.desktop);
  await p.phone.reload();
  await settle(p.phone);
  await dismiss(p.phone);
}

// ------------------------------------------------------------------ signed out
const signedOut = (async () => {
  const pages = { phone: await context('phone'), desktop: await context('desktop') };
  const code = invite();
  let i = 0;
  for (const [name, path] of [
    ['inicio-sin-sesion', '/'], ['entrar', '/login'], ['recuperar-contrasena', '/forgot'],
    ['nueva-contrasena', '/reset?token=invalido'], ['confirmar-correo-malo', '/verify?token=invalido'],
    ['invitacion', `/invite/${code}`], ['invitacion-caducada', '/invite/NOVALE'],
    ['como-se-juega', '/help'], ['novedades', '/news'], ['privacidad', '/privacy'], ['condiciones', '/terms'], ['cookies', '/cookies'],
    ['pagina-que-no-existe', '/esto-no-existe']
  ]) {
    await goto({ pages }, path);
    await shot(name, pages, ++i);
  }
  if (i !== SIGNED_OUT) throw new Error(`SIGNED_OUT should be ${i}`);
  for (const page of Object.values(pages)) await page.context().close();
})();
signedOut.catch(() => {}); // it is awaited at the end

// ------------------------------------------------------------------ accounts
const ana = await person('Ana', async (p) => {
  await p.desktop.waitForLoadState('networkidle');
  await shot('bienvenida', p.pages);
});
const bea = await person('Bea');

await goto(ana, '/');
await shot('inicio-cuenta-nueva', ana.pages);
await goto(ana, '/games');
await shot('mis-partidas-vacia', ana.pages);
await goto(ana, '/profile');
await shot('perfil', ana.pages);
await goto(ana, '/achievements');
await shot('logros', ana.pages);
await goto(ana, '/settings');
await shot('ajustes', ana.pages);
await goto(ana, '/games/new');
await shot('nueva-partida', ana.pages);

// ------------------------------------------------------------------ lobby
const { id: gid } = await api(ana.desktop, 'POST', '/games', { name: 'Partida de los domingos', board_id: 'default' });
await goto(ana, `/games/${gid}`);
await shot('sala-de-espera-sola', ana.pages);
await goto(bea, `/games/${gid}`);
await shot('sala-de-espera-invitada', bea.pages);
await api(bea.desktop, 'POST', `/games/${gid}/join`, {});
await goto(ana, `/games/${gid}`);
await shot('sala-de-espera-completa', ana.pages);
let game = await api(ana.desktop, 'POST', `/games/${gid}/start`);

const first = game.participants.find((x) => x.id === game.current_participant_id).name === 'Ana' ? ana : bea;
const second = first === ana ? bea : ana;
const eid = Object.fromEntries(game.participants.map((x) => [x.name, x.engine_id]));
const state = (body) => api(first.desktop, 'POST', `/test/games/${gid}/state`, body);
const dice = (rolls) => api(first.desktop, 'POST', '/test/dice', { rolls });

// ------------------------------------------------------------------ the game
await openGame(first, gid);
await shot('partida-te-toca', first.pages);
await openGame(second, gid);
await shot('partida-turno-de-otra', second.pages);
for (const [label, name] of [['Jugadoras', 'pestana-jugadoras'], ['Propiedades', 'pestana-propiedades'],
  ['Tratos', 'pestana-tratos'], ['Historial', 'pestana-historial'], ['Chat', 'pestana-chat']]) {
  await tab(first, label);
  await shot(name, first.pages);
}
for (const page of Object.values(first.pages)) await page.keyboard.press('Escape');
await press(first.phone.getByRole('tab', { name: /^Tablero/ }), 'phone: Tablero');

// land on a free street: buy or not
await dice([[2, 4]]); // 0 -> 6: Paseo da Corredoira
await act(first, gid, /Tirar los dados/);
await shot('comprar-o-no', first.pages);
await act(first, gid, /Que se subaste|No comprar/);
await shot('subasta', first.pages);
await openGame(second, gid);
await shot('subasta-otra-jugadora', second.pages);

// a square's title deed
await press(first.desktop.getByRole('button', { name: /Rúa das Monxas|Monxas/ }).first(), 'desktop: Monxas');
await press(first.phone.getByRole('button', { name: /Rúa das Monxas|Monxas/ }).first(), 'phone: Monxas');
await shot('escritura-de-una-calle', first.pages);
await openGame(first, gid);

// a card
await act(first, gid, /Terminar turno/).catch(() => {});
game = await api(first.desktop, 'GET', `/games/${gid}`);
const turnOf = game.participants.find((x) => x.id === game.current_participant_id).name === first.name ? first : second;
const other = turnOf === first ? second : first;
await api(turnOf.desktop, 'POST', `/test/games/${gid}/state`, { players: { [eid[turnOf.name]]: { position: 5 } } });
await api(turnOf.desktop, 'POST', '/test/dice', { rolls: [[1, 1]] }); // 5 -> 7: Suerte (doubles)
await turnOf.desktop.reload();
await turnOf.desktop.getByRole('button', { name: /Tirar los dados/ }).click();
await turnOf.desktop.locator('.layout[data-animating="true"]').waitFor({ timeout: 4000 }).catch(() => {});
await settle(turnOf.desktop);
await shot('carta-de-suerte', { desktop: turnOf.desktop });
await dismiss(turnOf.desktop);

// "while you were away"
await openGame(other, gid, { keepOverlays: true });
await shot('mientras-no-estabas', other.pages);
await openGame(other, gid);

// whoever has to roll now (ends a pending turn first)
async function roller() {
  for (let i = 0; i < 4; i++) {
    const g = await api(first.desktop, 'GET', `/games/${gid}`);
    const p = g.participants.find((x) => x.id === g.current_participant_id).name === first.name ? first : second;
    await p.desktop.goto(`${BASE}/games/${gid}`);
    await settle(p.desktop);
    await dismiss(p.desktop);
    if (await p.desktop.getByRole('button', { name: /Tirar los dados|Tira otra vez/ }).first().isVisible().catch(() => false)) return p;
    const pending = p.desktop.getByRole('button', { name: /Que se subaste|No comprar|Terminar turno/ }).first();
    await pending.click().catch(() => {});
    await p.desktop.waitForTimeout(1500);
  }
  throw new Error('nobody can roll');
}

// Cruising
let r = await roller();
await api(r.desktop, 'POST', `/test/games/${gid}/state`, { players: { [eid[r.name]]: { in_jail: true, position: 10 } } });
await openGame(r, gid);
await shot('de-cruising', r.pages);
await api(r.desktop, 'POST', `/test/games/${gid}/state`, { players: { [eid[r.name]]: { in_jail: false } } });

// a debt to settle: owns two streets, little cash, lands on the IBI (200)
r = await roller();
await api(r.desktop, 'POST', `/test/games/${gid}/state`, {
  players: { [eid[r.name]]: { position: 2, cash: 150 } }, // owes 200, mortgaging both streets (75) covers it
  properties: { s01: { owner: eid[r.name] }, s02: { owner: eid[r.name] } }
});
await openGame(r, gid);
await api(r.desktop, 'POST', '/test/dice', { rolls: [[1, 1]] }); // 2 -> 4: IBI
await act(r, gid, /Tirar los dados|Tira otra vez/);
await shot('deuda-que-pagar', r.pages);
for (const [device, page] of Object.entries(r.pages)) await press(page.getByRole('tab', { name: 'Lo hago yo' }), `${device}: Lo hago yo`);
await shot('deuda-lo-hago-yo', r.pages);
const turnOfDebt = r;

// properties of mine, trade form, wall
await tab(turnOfDebt, 'Propiedades');
await shot('mis-propiedades', turnOfDebt.pages);
await tab(turnOfDebt, 'Tratos');
for (const page of Object.values(turnOfDebt.pages)) await press(page.getByRole('button', { name: /Proponer intercambio/ }), 'Proponer intercambio');
await shot('proponer-intercambio', turnOfDebt.pages);
await api(other.desktop, 'POST', `/games/${gid}/messages`, { text: '¿Alguien me vende #Monxas? Pago bien 😇' });
await api(turnOfDebt.desktop, 'POST', `/games/${gid}/messages`, { text: 'Ni de broma. Es mi calle favorita.' });
await openGame(turnOfDebt, gid);
await tab(turnOfDebt, 'Chat');
await shot('chat-con-mensajes', turnOfDebt.pages);

// the games list with a running game and a lobby
await api(ana.desktop, 'POST', '/games', { name: 'Sala nueva', board_id: 'usc' });
await goto(ana, '/games');
await shot('mis-partidas', ana.pages);
// home (v3)
await goto(ana, '/');
await shot('inicio', ana.pages);

// the end of a game
{
  const g = await api(other.desktop, 'GET', `/games/${gid}`);
  await api(other.desktop, 'POST', `/games/${gid}/actions`, { type: 'resign', version: g.version });
}
await openGame(ana, gid);
await shot('partida-terminada', ana.pages);
await goto(ana, '/games');
await shot('mis-partidas-con-terminada', ana.pages);

// updated legal texts must be accepted again
sql(`DELETE la FROM legal_acceptances la JOIN users u ON u.id = la.user_id WHERE u.display_name = 'Ana' AND la.document = 'privacy'`);
await goto(ana, '/');
await shot('aceptar-textos-actualizados', ana.pages);

// Galician
await api(bea.desktop, 'PATCH', '/me', { locale: 'gl' });
for (const page of Object.values(bea.pages)) await page.evaluate(() => localStorage.setItem('ptaspoly.locale', 'gl'));
await goto(bea, '/games');
await shot('mis-partidas-en-gallego', bea.pages);
await goto(bea, '/profile');
await shot('perfil-en-gallego', bea.pages);
await goto(bea, '/settings');
await shot('axustes-en-gallego', bea.pages);

await signedOut;
await browser.close();
console.log(`${done.length} screens in ${SHOTS}`);
if (missed.length) { console.error(`\n${missed.length} things not found:\n  ` + missed.join('\n  ')); process.exit(1); }
