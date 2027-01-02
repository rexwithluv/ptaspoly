// The ways through the app, walked as people do, on a phone and on a computer: getting in with every kind
// of link, coming back, and what to do when something has expired. Needs the stack with
// PTASPOLY_TEST_MODE=true and its mailbox (MAILPIT_URL).
//   node e2e/flows.mjs            FLOWS=room,reset node e2e/flows.mjs   (only some)
import { execSync } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { totp } from './totp.mjs';
import AxeBuilder from '@axe-core/playwright';
import { chromium, devices } from 'playwright';

const BASE = process.env.BASE_URL ?? 'http://localhost:8080';
const API = `${new URL(BASE).pathname.replace(/\/$/, '')}/api`;
const MAIL = process.env.MAILPIT_URL ?? 'http://localhost:8025';
const SHOTS = process.env.SHOTS_DIR;
if (SHOTS) mkdirSync(SHOTS, { recursive: true });
const ONLY = process.env.FLOWS ? process.env.FLOWS.split(',') : null;
// FLOWS_PART=1/2: one of several computers sharing the work (.github/workflows/ci.yml)
const [PART, PARTS] = (process.env.FLOWS_PART ?? '1/1').split('/').map(Number);
const sh = (cmd) => execSync(cmd, { encoding: 'utf8' });
const sql = (q) => sh(`docker compose exec -T mariadb mariadb -uptaspoly -p"$\{MARIADB_PASSWORD:-ptaspoly-dev-password\}" ptaspoly -N -e "${q}"`);
const assert = (cond, msg) => { if (!cond) throw new Error('ASSERTION FAILED: ' + msg); };
const PASSWORD = 'una frase bastante larga', OTHER = 'otra frase igual de larga';
const stamp = Date.now();
const DEVICES = { phone: { ...devices['iPhone 13'] }, desktop: { viewport: { width: 1280, height: 900 } } };
const problems = [];

sql('DELETE FROM rate_limit_hits'); // many accounts from one connection
const registration = (open) => sql(`INSERT INTO server_settings (name, value, updated_at) VALUES ('registration_open', '${open}', NOW()) ON DUPLICATE KEY UPDATE value = '${open}'`);
registration(true);
const browser = await chromium.launch();

let count = 0;
const address = (name) => `${name.toLowerCase().normalize('NFD').replace(/[^a-z]/g, '')}.${++count}.fl.${stamp}@example.com`;
const path = (page) => { const u = new URL(page.url()); return u.pathname + u.search; };

async function open(device, extra = {}) {
  const ctx = await browser.newContext({ ...DEVICES[device], locale: 'es-ES', reducedMotion: 'reduce', ...extra });
  const page = await ctx.newPage();
  // a page that sends you on before it has finished opening («/» to the front page) is not an error
  page.on('pageerror', (e) => e.message !== 'navigation aborted' && problems.push(`[${device}] page error at ${path(page)}: ${e.message}${e.stack?.split('\n').slice(1, 3).join('') ?? ''}`));
  return page;
}
async function api(page, method, url, body) {
  const res = await page.evaluate(async ([url, method, body]) => {
    const r = await fetch(url, { method, credentials: 'same-origin', headers: { 'X-Requested-With': 'ptaspoly', ...(body ? { 'Content-Type': 'application/json' } : {}) }, body: body ? JSON.stringify(body) : undefined });
    const text = await r.text();
    return { status: r.status, body: text ? JSON.parse(text) : null };
  }, [`${API}${url}`, method, body ?? null]);
  if (res.status >= 300) throw new Error(`${method} ${url} -> ${res.status} ${JSON.stringify(res.body)}`);
  return res.body;
}
/** somebody with an account already, signed in on this page */
async function member(device, name, extra) {
  const page = await open(device, extra);
  await page.goto(`${BASE}/hello`);
  const email = address(name);
  await api(page, 'POST', '/auth/register', { email, password: PASSWORD, display_name: name, address: 'f', accept_legal: true, adult: true });
  return { page, email, name };
}
async function room(host, options = {}) {
  return (await api(host.page, 'POST', '/games', { name: 'Sala dos domingos', ...options })).id;
}
/** the sign-up form, as somebody new fills it in */
async function signUp(page, name) {
  const email = address(name);
  await page.getByLabel('Nombre visible').fill(name);
  await page.getByLabel('Correo electrónico').fill(email);
  await page.getByLabel('Contraseña').fill(PASSWORD);
  for (const box of await page.getByRole('checkbox').all()) await box.check(); // terms and 18+
  await page.getByRole('button', { name: 'Crear cuenta' }).click();
  await page.waitForURL(/\/welcome/);
  return email;
}
async function signIn(page, email, password = PASSWORD) {
  await page.getByLabel('Correo electrónico').fill(email);
  await page.getByLabel('Contraseña').fill(password);
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
}
async function mailLink(to, subject) {
  for (let i = 0; i < 80; i++) {
    const found = await (await fetch(`${MAIL}/api/v1/search?query=${encodeURIComponent(`to:"${to}" subject:"${subject}"`)}`)).json();
    if (found.messages?.length) {
      const msg = await (await fetch(`${MAIL}/api/v1/message/${found.messages[0].ID}`)).json();
      const link = new URL(msg.Text.match(/https?:\/\/\S+/)[0]);
      return `${BASE}${link.pathname.slice(new URL(BASE).pathname.replace(/\/$/, '').length)}${link.search}`;
    }
    await new Promise((r) => setTimeout(r, 400));
  }
  throw new Error(`no e-mail «${subject}» for ${to}`);
}
/** what the dice will say, and the throw: one queue for the whole server, so one walk at a time */
let table = Promise.resolve();
function throwing(page, dice, fn) {
  const mine = table.then(async () => { await api(page, 'POST', '/test/dice', { rolls: [dice] }); await fn(); });
  table = mine.catch(() => {});
  return mine;
}
/** the advice shown once in each device */
async function readAdvice(page) {
  for (const label of ['Vale', 'Entendido']) {
    const b = page.getByRole('button', { name: label, exact: true });
    if (await b.first().isVisible().catch(() => false)) await b.first().click();
  }
}
/** a button that may still be waiting for the animation to end */
const press = async (scope, name) => { const b = scope.getByRole('button', { name }).first(); await b.waitFor({ timeout: 20000 }); await b.click({ timeout: 20000 }); };
const seen = new Set();
/** a screen that matters: its accessibility and, if asked for, its picture */
async function look(page, device, name) {
  if (seen.has(device + name)) return;
  seen.add(device + name);
  await page.waitForTimeout(400); // the change of page fades in
  await page.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running' || a.effect?.target?.matches('.bar') || a.effect?.getComputedTiming().iterations === Infinity), null, { timeout: 5000 }).catch(() => {});
  await page.evaluate(() => scrollTo(0, 0));
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/${name}-${device}.png`, fullPage: true });
  const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
  for (const v of violations) problems.push(`${name} (${device}): ${v.id} ${v.help}\n      ${v.nodes.slice(0, 3).map((n) => n.target.join(' ')).join('\n      ')}`);
  const wide = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  if (wide > 1) problems.push(`${name} (${device}): ${wide}px wider than the screen`);
}
const inRoom = (page, id) => page.waitForURL((u) => u.pathname.endsWith(`/games/${id}`), { timeout: 15000 })
  .catch(async () => { throw new Error(`not in the room but at ${path(page)}, which says: ${(await page.locator('main').innerText()).replace(/\s+/g, ' ').slice(0, 300)}`); });

// ---------------------------------------------------------------- no account, or not signed in
const flows = {
  /** the room's link, the one everybody shares */
  async room(device) {
    const host = await member(device, 'Ana');
    const id = await room(host);
    await host.page.goto(`${BASE}/games/${id}`);
    await host.page.getByRole('button', { name: 'Compartir enlace' }).click();
    const sheet = host.page.getByRole('dialog', { name: 'Compartir enlace' });
    const link = await sheet.getByLabel('Enlace de la sala').inputValue();
    assert(new URL(link).pathname.endsWith(`/games/${id}`), `the link is the room's: ${link}`);
    assert(await sheet.getByRole('textbox').count() === 1 && await sheet.getByRole('button', { name: 'Crear invitación' }).count() === 0, 'one link for everybody');
    await look(host.page, device, 'compartir-sala');

    // without an account: why, create it, and in the room
    const page = await open(device);
    await page.goto(link);
    await page.getByRole('heading', { name: 'Te espera una partida' }).waitFor();
    await look(page, device, 'entrar-con-partida');
    const button = page.getByRole('link', { name: 'Crear cuenta' });
    assert((await button.boundingBox()).y < page.viewportSize().height - 40, '«Crear cuenta» is in sight without scrolling');
    await button.click();
    await page.getByText('Al terminar te llevamos a la partida').waitFor();
    await look(page, device, 'crear-cuenta-con-partida');
    // back and forth between the two doors, and it is not forgotten
    await page.getByRole('link', { name: 'Entra aquí' }).click();
    await page.getByRole('heading', { name: 'Te espera una partida' }).waitFor();
    await page.getByRole('link', { name: 'Crear cuenta' }).click();
    await signUp(page, 'Bea');
    await look(page, device, 'bienvenida-con-partida');
    await page.getByRole('button', { name: 'Ir a la partida' }).click();
    await inRoom(page, id);
    await page.getByRole('button', { name: /^Unirme/ }).click();
    await page.getByText(/^Esperando a que Ana/).waitFor();

    // with an account and no session
    const old = await member(device, 'Cris');
    await api(old.page, 'POST', '/auth/logout');
    await old.page.goto(link);
    await signIn(old.page, old.email);
    await inRoom(old.page, id);
    // already in: the way in opens by itself, and leads there
    await old.page.goto(`${BASE}/login?next=${encodeURIComponent(new URL(link).pathname)}`);
    await inRoom(old.page, id);
    await old.page.goto(`${BASE}/login`);
    await old.page.waitForURL(new RegExp(`${BASE}/?$`));
  },

  /** an invitation with a code (also the one of the administration) */
  async invitation(device) {
    const host = await member(device, 'Ana');
    const id = await room(host);
    const invite = async (body) => (await api(host.page, 'POST', '/invitations', { game_id: id, ...body })).code;
    const code = await invite({ max_uses: 2 });
    // signed in: straight to the room
    const old = await member(device, 'Bea');
    await old.page.goto(`${BASE}/invite/${code}`);
    await inRoom(old.page, id);
    // with an account, without a session
    await api(old.page, 'POST', '/auth/logout');
    await old.page.goto(`${BASE}/invite/${code}`);
    await old.page.getByText('¿Ya tienes cuenta?').waitFor();
    await look(old.page, device, 'invitacion');
    await old.page.getByRole('link', { name: 'Entrar', exact: true }).click();
    await old.page.getByLabel('Nombre visible').waitFor({ state: 'detached' }); // both pages have an address and a password
    await signIn(old.page, old.email);
    await inRoom(old.page, id);
    // new here
    const page = await open(device);
    await page.goto(`${BASE}/invite/${code}`);
    await signUp(page, 'Cris');
    await page.getByRole('button', { name: 'Ir a la partida' }).click();
    await inRoom(page, id);
    // used up and expired: it says so, with a way out for whoever is in and whoever is not
    const once = await invite({ max_uses: 1 }), late = await invite({ max_uses: 1 });
    sql(`UPDATE invitations SET uses = 1 WHERE code = '${once}'`);
    sql(`UPDATE invitations SET expires_at = '2020-01-01' WHERE code = '${late}'`);
    const visitor = await open(device);
    for (const bad of [once, late]) {
      await visitor.goto(`${BASE}/invite/${bad}`);
      await visitor.getByText('Esta invitación no vale').waitFor();
      await visitor.getByRole('link', { name: 'Crear cuenta' }).waitFor();
      await page.goto(`${BASE}/invite/${bad}`);
      await page.getByRole('link', { name: 'Ir a mis partidas' }).waitFor();
    }
    await look(visitor, device, 'invitacion-caducada');
    // a room that is full says so; one that has begun without you, too
    const small = await room(host, { settings: { max_players: 2 } });
    await api(old.page, 'POST', `/games/${small}/join`, {});
    await page.goto(`${BASE}/games/${small}`);
    await page.getByText('La sala está completa').waitFor();
    assert(await page.getByRole('button', { name: /^Unirme/ }).count() === 0, 'no button that cannot work');
    await look(page, device, 'sala-llena');
    await api(host.page, 'POST', `/games/${small}/start`);
    await page.goto(`${BASE}/games/${small}`);
    await page.getByText('haya empezado sin ti').waitFor();
    await look(page, device, 'partida-empezada');
  },

  /** somebody's friend link */
  async friend(device) {
    const ana = await member(device, 'Ana');
    const { code } = await api(ana.page, 'GET', '/friends');
    const page = await open(device);
    await page.goto(`${BASE}/friends?code=${code}`);
    await page.getByRole('heading', { name: 'Te espera una amistad' }).waitFor();
    await page.getByRole('link', { name: 'Crear cuenta' }).click();
    await signUp(page, 'Bea');
    await page.getByRole('button', { name: 'Ver quién me pasó el enlace' }).click();
    await page.waitForURL(/\/friends/);
    await page.getByRole('button', { name: /Añadir|Enviar solicitud/ }).first().waitFor();
    await page.getByText('Ana', { exact: true }).first().waitFor();
    await look(page, device, 'amistad-con-enlace');
  },

  /** a forgotten password, on the way to a room */
  async reset(device) {
    const host = await member(device, 'Ana');
    const id = await room(host);
    const bea = await member(device, 'Bea');
    await api(bea.page, 'POST', '/auth/logout');
    const page = bea.page;
    await page.goto(`${BASE}/games/${id}`);
    await page.getByLabel('Correo electrónico').fill(bea.email);
    await page.getByRole('link', { name: '¿Olvidaste la contraseña?' }).click();
    assert(await page.getByLabel('Correo electrónico').inputValue() === bea.email, 'the address does not have to be typed again');
    await page.getByRole('button', { name: 'Enviar enlace' }).click();
    await page.getByRole('button', { name: 'No me llega: enviarlo otra vez' }).waitFor();
    await look(page, device, 'contrasena-enviada');
    const link = await mailLink(bea.email, 'contraseña');
    const other = await open(device); // the e-mail opens in another browser
    await other.goto(link);
    const field = other.getByLabel('Contraseña nueva').or(other.getByLabel('Nueva contraseña'));
    await field.fill(OTHER);
    assert(await field.getAttribute('type') === 'password', 'hidden to begin with');
    await other.getByRole('button', { name: 'Ver contraseña' }).click();
    assert(await field.getAttribute('type') === 'text', '«Ver» shows what is written');
    await look(other, device, 'contrasena-nueva');
    await other.getByRole('button', { name: 'Ocultar contraseña' }).click();
    await other.getByRole('button', { name: 'Guardar' }).click();
    await inRoom(other, id);
    // the same link again: another one, right there
    await page.goto(link);
    await page.getByRole('textbox').fill(OTHER);
    await page.getByRole('button', { name: 'Guardar' }).click();
    await page.getByText('Este enlace ya no vale').waitFor();
    await look(page, device, 'contrasena-caducada');
    await page.getByRole('link', { name: 'Pedir otro enlace' }).click();
    await page.getByRole('button', { name: 'Enviar enlace' }).waitFor();
  },

  /** the same with two-step verification: the inbox alone does not open the door */
  async twoSteps(device) {
    const host = await member(device, 'Ana');
    const id = await room(host);
    const bea = await member(device, 'Bea'), page = bea.page;
    const { secret } = await api(page, 'POST', '/me/2fa/setup', { password: PASSWORD });
    const { recovery_codes: codes } = await api(page, 'POST', '/me/2fa/enable', { code: totp(secret) });
    await api(page, 'POST', '/auth/logout');
    await api(page, 'POST', '/auth/forgot-password', { email: bea.email, next: `${new URL(BASE).pathname.replace(/\/$/, '')}/games/${id}` });
    await page.goto(await mailLink(bea.email, 'contraseña'));
    await page.getByRole('textbox').fill(OTHER);
    await page.getByRole('button', { name: 'Guardar' }).click();
    await page.getByText('Entra con ella y con el código').waitFor();
    assert(await page.evaluate((u) => fetch(u).then((r) => r.status), `${API}/me`) === 401, 'no session yet');
    await look(page, device, 'contrasena-dos-pasos');
    await signIn(page, bea.email, OTHER);
    await page.getByLabel('Código de la app').fill(codes[0]);
    await page.getByRole('button', { name: /Entrar|Comprobar|Continuar/ }).click();
    await inRoom(page, id);
  },

  /** the link that confirms the address, twice */
  async confirm(device) {
    const { page, email } = await member(device, 'Ana');
    await page.goto(`${BASE}/verify?token=este-no-vale-nada`);
    await page.getByText('El enlace no vale').waitFor();
    await look(page, device, 'confirmar-caducado');
    await page.getByRole('button', { name: 'Enviarme otro enlace' }).click();
    await page.getByText(email).waitFor();
    const link = await mailLink(email, 'correo');
    const visitor = await open(device);
    await visitor.goto(`${BASE}/verify?token=este-no-vale-nada`);
    await visitor.getByText('Entra y, si aún falta confirmar').waitFor();
    await visitor.getByRole('link', { name: 'Entrar' }).waitFor();
    await page.goto(link);
    await page.getByText('¡Correo confirmado!').waitFor();
    await page.goto(link);
    await page.getByText('ya está confirmado').waitFor();
  },

  /** nobody is sent out of the app, and an address that does not exist says so */
  async addresses(device) {
    const { page, email } = await member(device, 'Ana');
    for (const bad of ['//example.org/x', '/\\example.org/x', 'https://example.org/x', '/login?next=/login']) {
      await page.goto(`${BASE}/login?next=${encodeURIComponent(bad)}`);
      await page.waitForURL(new RegExp(`${BASE}/?$`));
    }
    const visitor = await open(device);
    await visitor.goto(`${BASE}/no-existe`);
    await visitor.getByRole('heading', { name: 'Esta página no existe' }).waitFor();
    await look(visitor, device, 'no-existe');
    await visitor.getByRole('link', { name: 'Ir al inicio' }).click();
    await visitor.waitForURL(/\/hello$/);
    // a plain sign-in, and a wrong password that keeps what was written
    await visitor.getByRole('link', { name: 'Entrar' }).first().click();
    await look(visitor, device, 'entrar');
    await signIn(visitor, email, 'esta no es la buena');
    await visitor.getByText('Correo o contraseña incorrectos').waitFor();
    await signIn(visitor, email);
    await visitor.waitForURL(new RegExp(`${BASE}/?$`));
  },

  /** another device: no beginner's welcome, and the notices are offered once */
  async newDevice(device) {
    const { page } = await member(device, 'Ana');
    // the browser of the tests says no to notices before anybody asks
    await page.addInitScript(() => Object.defineProperty(Notification, 'permission', { get: () => 'default' }));
    await page.goto(`${BASE}/games`);
    await page.getByRole('heading', { name: 'Tus partidas' }).waitFor();
    assert(/\/games$/.test(page.url()), 'the games, and not the welcome');
    if (device === 'desktop' && (await api(page, 'GET', '/me')).push_available) {
      const notice = page.getByRole('complementary').filter({ hasText: '¿Te avisamos en este dispositivo?' });
      await notice.waitFor();
      await look(page, device, 'avisos-en-este-dispositivo');
      await notice.getByRole('button', { name: 'Ahora no' }).click();
      await page.reload();
      await page.getByRole('heading', { name: 'Tus partidas' }).waitFor();
      await page.waitForTimeout(300);
      assert(await notice.count() === 0, 'asked once');
    }
    // bringing somebody to the app: its address, for everybody
    await page.getByRole('button', { name: /^Invitar a .* a la app$/ }).click();
    const box = page.getByLabel(/^Enlace de /);
    assert(new URL(await box.inputValue()).pathname === `${new URL(BASE).pathname.replace(/\/$/, '')}/`, 'the address of the app');
  },

  // -------------------------------------------------------------- the account
  /** new legal texts: what fails is said, and there is a way out */
  async legal(device) {
    const { page, email } = await member(device, 'Ana');
    sql(`DELETE FROM legal_acceptances WHERE user_id = (SELECT id FROM users WHERE email = '${email}')`);
    await page.goto(`${BASE}/`);
    const dialog = page.getByRole('dialog', { name: 'Hemos actualizado los textos legales' });
    await dialog.waitFor();
    assert(await dialog.evaluate((el) => el.contains(document.activeElement)), 'the focus is in the dialog');
    await page.route('**/api/me/legal-acceptances', (r) => r.abort());
    await dialog.getByRole('button', { name: 'Aceptar y continuar' }).click();
    await dialog.getByRole('alert').waitFor();
    await look(page, device, 'condiciones-nuevas');
    await page.unroute('**/api/me/legal-acceptances');
    await dialog.getByRole('button', { name: 'Aceptar y continuar' }).click();
    await dialog.waitFor({ state: 'detached' });
    sql(`DELETE FROM legal_acceptances WHERE user_id = (SELECT id FROM users WHERE email = '${email}')`);
    await page.reload();
    await dialog.getByRole('button', { name: 'Salir' }).click();
    await page.waitForURL(/\/login/);
  },

  /** deleting the account: its password, a message of the app, and out */
  async goodbye(device) {
    const { page, email } = await member(device, 'Ana');
    page.on('dialog', (d) => { problems.push(`a box of the browser: ${d.message()}`); d.dismiss(); });
    await page.goto(`${BASE}/settings#p-data`);
    const form = page.locator('form', { has: page.getByRole('button', { name: /Borrar (mi|la) cuenta/ }) });
    await form.getByRole('textbox').fill('esta no es la buena');
    await form.getByRole('button', { name: /Borrar (mi|la) cuenta/ }).click();
    await form.getByText('no es correcta').waitFor();
    await look(page, device, 'borrar-cuenta');
    await form.getByRole('textbox').fill(PASSWORD);
    await form.getByRole('button', { name: /Borrar (mi|la) cuenta/ }).click();
    await page.waitForURL(/\/hello$/);
    await page.getByText('Cuenta borrada').waitFor();
    await page.goto(`${BASE}/login`);
    await signIn(page, email);
    await page.getByText('Correo o contraseña incorrectos').waitFor();
  },

  // -------------------------------------------------------------- the room and the game
  /** leaving a room you made: it says who keeps it, or that it goes */
  async leaving(device) {
    const ana = await member(device, 'Ana'), bea = await member(device, 'Bea');
    const id = await room(ana);
    let joins = 0;
    await bea.page.route('**/join', async (r) => { joins++; await new Promise((ok) => setTimeout(ok, 500)); await r.continue(); });
    await bea.page.goto(`${BASE}/games/${id}`);
    await bea.page.getByRole('button', { name: /^Unirme/ }).dblclick();
    await bea.page.getByText(/^Esperando a que Ana/).waitFor();
    assert(joins === 1, `pressed twice, asked once (${joins})`);
    await ana.page.goto(`${BASE}/games/${id}`);
    await ana.page.getByText('Bea', { exact: true }).waitFor();
    await ana.page.getByRole('button', { name: 'Salir de la sala' }).click();
    const box = ana.page.getByRole('alertdialog');
    await box.getByText('la lleva Bea').waitFor();
    await look(ana.page, device, 'salir-de-la-sala');
    await box.getByRole('button', { name: 'Salir de la sala' }).click();
    await ana.page.waitForURL(/\/games$/);
    // hers now: she can start it, and if she leaves there is nobody left
    await bea.page.reload();
    await bea.page.getByRole('button', { name: 'Empezar partida' }).waitFor();
    await bea.page.getByRole('button', { name: 'Salir de la sala' }).click();
    await bea.page.getByRole('alertdialog').getByRole('button', { name: 'Salir y borrar la sala' }).click();
    await bea.page.waitForURL(/\/games$/);
    await ana.page.goto(`${BASE}/games/${id}`);
    await ana.page.getByRole('heading', { name: 'No puedes ver esta partida' }).waitFor();
  },

  /** an auction waiting for your bid: on a phone the bar takes you to it */
  async auction(device) {
    const ana = await member(device, 'Ana'), bea = await member(device, 'Bea');
    const id = await room(ana);
    await api(bea.page, 'POST', `/games/${id}/join`, {});
    const game = await api(ana.page, 'POST', `/games/${id}/start`);
    const [first, second] = game.participants.find((p) => p.id === game.current_participant_id).is_me ? [ana, bea] : [bea, ana];
    // straight onto a property nobody has: declined, it goes to auction
    const act = async (type) => api(first.page, 'POST', `/games/${id}/actions`, { type, version: (await api(first.page, 'GET', `/games/${id}`)).version });
    await throwing(first.page, [1, 2], () => act('roll'));
    await act('decline');
    const { page } = second;
    await page.goto(`${BASE}/games/${id}`);
    await page.getByRole('tab', { name: /Historial/ }).waitFor();
    await readAdvice(page);
    const card = page.locator('.auction').first();
    const above = await page.evaluate(() => document.querySelector('.auction').getBoundingClientRect().top < document.querySelector('.autopilot').getBoundingClientRect().top);
    assert(above, 'the auction goes before «Jugar en automático»');
    assert(await page.evaluate(() => document.querySelector('.autopilot').getBoundingClientRect().height < 60), '«Jugar en automático» is one line');
    if (device === 'phone') {
      const bar = page.getByRole('button', { name: 'Te falta 1 puja' });
      await bar.waitFor();
      await look(page, device, 'subasta-en-la-barra');
      await bar.click();
      await page.waitForFunction(() => { const r = document.querySelector('.auction').getBoundingClientRect(); return r.top >= 0 && r.top < innerHeight * 0.7; });
      await bar.waitFor({ state: 'detached' });
    }
    await card.waitFor();
  },

  // what a search engine, or whoever types an address by hand, finds: only with the real web server
  // (frontend/nginx.conf), not with the development one
  async web(device) {
    const page = await open(device);
    await page.addInitScript(() => {
      window.moved = 0;
      new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.moved += e.value; }).observe({ type: 'layout-shift', buffered: true });
    });
    const root = BASE.replace(/\/$/, '');
    const get = async (url) => { const r = await page.request.get(`${root}${url}`); return { status: r.status(), type: r.headers()['content-type'] ?? '', text: await r.text() }; };
    const robots = await get('/robots.txt');
    assert(robots.type.startsWith('text/plain') && robots.text.startsWith('User-agent: *') && !robots.text.includes('<'), `robots.txt: ${robots.type}`);
    const map = await get('/sitemap.xml');
    const pages = [...map.text.matchAll(/<loc>https?:\/\/[^/]+([^<]*)<\/loc>/g)].map((m) => m[1]);
    assert(map.type.includes('xml') && pages.length >= 8, `sitemap.xml: ${map.type}, ${pages.length} pages`);
    assert((await get('/favicon.ico')).type.startsWith('image/'), 'favicon.ico is not a picture');
    for (const missing of ['/.env', '/wp-login.php', '/nothing.js', '/_app/immutable/nothing.js']) assert((await get(missing)).status === 404, `${missing} is there?`);
    for (const screen of ['/invite/ABC', '/games/abc', '/news']) assert((await get(screen)).status === 200, `${screen} does not open`);

    const head = () => page.evaluate(() => ({
      title: document.title, description: document.querySelector('meta[name=description]')?.content,
      canonical: document.querySelector('link[rel=canonical]')?.href, robots: document.querySelector('meta[name=robots]')?.content, moved: window.moved
    }));
    const seen = new Set();
    for (const p of pages) {
      await page.goto(`${root}${p}`);
      await page.locator('main h1').first().waitFor();
      await page.waitForLoadState('networkidle');
      const h = await head();
      assert(!h.robots && h.canonical?.endsWith(p), `${p}: robots ${h.robots}, canonical ${h.canonical}`);
      assert(h.moved < 0.1, `${p}: what is on the screen jumps while it loads (${h.moved.toFixed(3)})`);
      assert(await page.locator('body > div > footer, footer').first().isVisible(), `${p}: no footer`);
      for (const said of [h.title, h.description]) { assert(said && !seen.has(said), `${p}: «${said}» again`); seen.add(said); }
    }
    for (const p of ['/invite/ABC', '/reset?token=x', '/forgot', '/there-is-no-such-page', '/nothing.pdf']) {
      await page.goto(`${root}${p}`);
      await page.locator('main h1').first().waitFor();
      const h = await head();
      assert(h.robots === 'noindex' && !h.canonical, `${p} may appear in a search engine`);
      assert(h.title.includes(' · '), `${p}: its title is only «${h.title}»`);
    }
  },
  /** somebody who plays: from the account just made to the next game, always through what is on screen */
  async player(device) {
    const ana = await open(device), bea = await open(device);
    const main = (page) => page.locator('main');
    await ana.goto(`${BASE}/hello`);
    await main(ana).getByRole('link', { name: 'Crear cuenta' }).first().click();
    await ana.waitForURL(/\/register/);
    await signUp(ana, 'Ana');
    await look(ana, device, 'j01-bienvenida');
    await ana.locator('.practice').getByRole('button', { name: 'Ahora no' }).click();
    await ana.waitForURL((u) => !u.pathname.includes('welcome'));
    // what to do next is in sight, and the practice just put off does not come first again
    const start = main(ana).getByRole('link', { name: 'Nueva partida' });
    await ana.getByRole('heading', { name: 'Tu primera partida' }).waitFor();
    await ana.locator('.practice').waitFor();
    assert((await start.boundingBox()).y < (await ana.locator('.practice').boundingBox()).y, '«Nueva partida» before the practice');
    await look(ana, device, 'j02-inicio-nuevo');

    // a game: created, with somebody who comes from the link
    await ana.getByRole('link', { name: 'Partidas', exact: true }).first().click();
    await ana.waitForURL(/\/games$/);
    await look(ana, device, 'j03-partidas-vacio');
    await ana.getByRole('link', { name: /Nueva partida/ }).first().click();
    await ana.getByLabel('Nombre de la partida').fill('A de sempre');
    await look(ana, device, 'j04-nueva');
    await ana.getByRole('button', { name: 'Crear partida' }).click();
    await ana.getByRole('heading', { name: 'A de sempre' }).waitFor();
    await look(ana, device, 'j05-sala');
    const link = ana.url();
    await bea.goto(link);
    await bea.getByRole('link', { name: 'Crear cuenta' }).click();
    await bea.waitForURL(/\/register/);
    await signUp(bea, 'Bea');
    await bea.getByRole('button', { name: 'Ir a la partida' }).click();
    await look(bea, device, 'j06-sala-sin-entrar');
    await bea.getByRole('button', { name: 'Unirme' }).click();
    await bea.getByText(/^Esperando a que Ana/).waitFor();
    // the room fills by itself, without reloading
    await ana.getByText('Bea', { exact: true }).waitFor({ timeout: 15000 });
    await ana.getByRole('button', { name: 'Empezar partida' }).click();
    for (const page of [ana, bea]) { await page.getByRole('tab', { name: /Historial/ }).waitFor({ timeout: 20000 }); await page.waitForTimeout(500); await readAdvice(page); }

    // a turn each: roll, buy, end
    const roll = /Tirar los dados/;
    await Promise.race([ana, bea].map((p) => p.getByRole('button', { name: roll }).first().waitFor({ timeout: 20000 })));
    const [first, second] = await ana.getByRole('button', { name: roll }).first().isVisible() ? [ana, bea] : [bea, ana];
    await look(first, device, 'j07-tu-turno');
    await look(second, device, 'j08-turno-ajeno');
    for (const [page, dice, name] of [[first, [1, 2], 'j09-compra'], [second, [2, 4], null]]) {
      await throwing(page, dice, async () => {
        await press(page, roll);
        await page.getByRole('button', { name: /^Comprar/ }).first().waitFor({ timeout: 20000 });
      });
      if (name) await look(page, device, name);
      await press(page, /^Comprar/);
      const end = page.getByRole('button', { name: /Terminar turno/ }).first();
      await end.waitFor({ timeout: 20000 });
      if (name) await look(page, device, 'j10-terminar');
      await end.click({ timeout: 20000 });
      await end.waitFor({ state: 'detached', timeout: 20000 });
    }
    // a trade: offered, changed by the other side and accepted
    await second.getByRole('tab', { name: 'Tratos' }).click();
    await look(second, device, 'j11-tratos');
    await second.getByRole('button', { name: /Proponer intercambio/ }).click();
    await second.locator('.trades').getByRole('button', { name: 'Añadir 10' }).first().or(second.locator('.trades').getByRole('radio').first()).first().waitFor();
    await look(second, device, 'j12-proponer');
    // a property for a property: on a phone one step each, on a computer both in sight
    const send = second.getByRole('button', { name: /^Enviar oferta/ });
    const next = second.getByRole('button', { name: 'Siguiente' });
    await second.locator('.trades').getByRole('button', { name: /Paseo da Corredoira/ }).click();
    if (device === 'phone') await next.click();
    await second.locator('.trades').getByRole('button', { name: /Catedral de Tui/ }).click();
    if (device === 'phone') await next.click();
    await look(second, device, 'j13-proponer-enviar');
    await send.click();
    await first.getByRole('tab', { name: /Tratos/ }).click();
    await first.getByRole('button', { name: 'Contraoferta' }).waitFor({ timeout: 15000 });
    await look(first, device, 'j14-oferta');
    await first.getByRole('button', { name: 'Contraoferta' }).click();
    await look(first, device, 'j15-contraoferta');
    await first.locator('.trades').getByRole('button', { name: 'Añadir 10' }).first().click();
    await press(first.locator('.trades'), /^Enviar/);
    await press(second, 'Aceptar');
    // a notice never covers the question
    const covered = await second.evaluate(() => { const q = document.querySelector('[role=alertdialog] p').getBoundingClientRect(); return [...document.querySelectorAll('.toast')].some((n) => { const r = n.getBoundingClientRect(); return r.top < q.bottom && r.bottom > q.top && r.left < q.right && r.right > q.left; }); });
    assert(!covered, 'the question can be read');
    await look(second, device, 'j16-aceptar');
    await press(second.getByRole('alertdialog'), 'Aceptar');
    await second.getByText('Aceptado').first().waitFor({ timeout: 15000 });
    await look(second, device, 'j17-trato-hecho');
    // a word in the chat
    await second.getByRole('tab', { name: /Chat/ }).click();
    await second.getByLabel('Escribe en el chat').fill('Boa xogada');
    await second.getByRole('button', { name: 'Enviar', exact: true }).click();
    await first.getByRole('tab', { name: /Chat/ }).click();
    await first.getByText('Boa xogada').waitFor({ timeout: 15000 });
    await look(first, device, 'j18-chat');
    for (const [tab, name] of [['Propiedades', 'j19-propiedades'], ['Historial', 'j20-historial']]) {
      await first.getByRole('tab', { name: tab }).click();
      await look(first, device, name);
    }
    // the end: one gives up, the other wins, and another round from there
    if (device === 'phone') await second.getByRole('tab', { name: /Tablero/ }).click();
    await second.locator('.strip.has-mine').click();
    await look(second, device, 'j21-jugadoras');
    await press(second, 'Abandonar partida');
    await look(second, device, 'j22-abandonar');
    await second.getByRole('alertdialog').getByRole('button').last().click();
    // a phone was on another tab: the bar says it is over and takes you there
    if (device === 'phone') await press(first, 'Ver cómo acabó');
    await first.getByRole('button', { name: /Revancha/ }).waitFor({ timeout: 20000 });
    // everybody's place, for the two of them, in sight without scrolling
    for (const page of [first, second]) {
      const rows = page.locator('.end .podium li');
      await rows.first().waitFor({ state: 'attached' });
      assert(await rows.count() === 2 && /Se fue/.test(await rows.last().innerText()), 'the winner first and who left last');
    }
    assert((await first.locator('.end').boundingBox()).y < first.viewportSize().height / 2, 'the ending is in sight');
    await look(first, device, 'j23-final');
    await first.getByRole('link', { name: 'Estadísticas' }).first().click();
    await first.locator('.chart').waitFor();
    const slider = first.getByRole('slider', { name: 'Ronda que se enseña' });
    await slider.press('Home');
    assert(/Al empezar.*1\.500 ptas/.test(await slider.getAttribute('aria-valuetext')), 'the slider says what each one had');
    await look(first, device, 'j23-estadisticas');
    await first.getByRole('link', { name: 'A de sempre' }).click();
    await first.locator('.end').waitFor();
    await look(second, device, 'j24-final-perdiendo');
    await first.getByRole('button', { name: /Revancha/ }).click();
    await first.getByRole('button', { name: 'Crear la revancha' }).waitFor();
    await look(first, device, 'j25-revancha');
    await first.getByRole('button', { name: 'Crear la revancha' }).click();
    await first.getByRole('button', { name: 'Empezar partida' }).waitFor();
    await second.goto(`${BASE}/`);
    await main(second).getByRole('link', { name: /A de sempre \(revancha\).*Sala de espera/ }).waitFor();
    await look(second, device, 'j26-inicio-con-partidas');
    await second.goto(`${BASE}/games`);
    await look(second, device, 'j27-partidas');
  },

  /** your people and your account: friends by @nick, and every page of the menu, there and back */
  async people(device) {
    const ana = await member(device, 'Ana'), bea = await member(device, 'Bea');
    const { username } = await api(bea.page, 'GET', '/me');
    // (a phone has them in tabs, a computer all in sight)
    const section = async (page, name) => { if (device === 'phone') await page.getByRole('tab', { name }).click(); };
    await ana.page.goto(`${BASE}/`);
    await ana.page.getByRole('navigation', { name: 'Secciones' }).getByRole('link', { name: 'Amigas' }).click();
    await ana.page.getByRole('heading', { name: 'Aún no tienes amistades' }).waitFor();
    await look(ana.page, device, 'p1-amistades-vacio');
    // the square leads straight to where somebody is added
    await ana.page.goto(`${BASE}/`);
    await ana.page.getByRole('link', { name: 'Trae a tu gente' }).click();
    await ana.page.getByLabel('@nick o código de amistad').fill(`@${username}`);
    await ana.page.getByRole('button', { name: 'Enviar solicitud' }).click();
    await ana.page.getByText('Solicitud enviada a Bea.').waitFor();
    // the one asked finds it from the top bar
    await bea.page.goto(`${BASE}/`);
    await bea.page.getByRole('navigation', { name: 'Secciones' }).getByRole('link', { name: /^Amigas/ }).click();
    await section(bea.page, /Solicitudes/);
    await look(bea.page, device, 'p2-solicitud');
    await bea.page.getByRole('button', { name: 'Aceptar a Ana' }).click();
    await bea.page.getByText('Ana y tú ya tenéis amistad.').waitFor();
    await section(bea.page, /^Amistades/);
    await bea.page.getByRole('link', { name: /Ana/ }).first().click();
    await bea.page.waitForURL(/\/friends\/\d+/);
    await bea.page.getByRole('heading', { name: 'Ana' }).first().waitFor();
    await look(bea.page, device, 'p3-perfil-ajeno');
    // what Ana has won: the three of her showcase, all of them by groups, and each one next to yours
    const won = (who, key, level) => sql(`REPLACE INTO achievements SELECT NULL, id, '${key}', ${level}, NOW(), NULL, NULL, 1, NOW() FROM users WHERE email = '${who.email}'`);
    for (const [key, level] of [['houses', 2], ['rents', 1], ['night_owl', 1], ['winner', 1], ['vip', 1]]) won(ana, key, level);
    won(bea, 'houses', 1);
    await bea.page.reload();
    await bea.page.getByRole('button', { name: 'Ver sus logros' }).click();
    const all = bea.page.getByRole('dialog', { name: 'Logros de Ana' });
    await all.getByText('1 que aún no conoces').waitFor();
    await look(bea.page, device, 'p3-logros-ajenos');
    await all.getByRole('button', { name: /^Fiebre del ladrillo Nivel 2 de 3/ }).click();
    const both = bea.page.getByRole('dialog', { name: 'Fiebre del ladrillo' });
    await both.getByText('Ana lo tiene').waitFor();
    await both.getByText('Tú también lo tienes').waitFor();
    await look(bea.page, device, 'p3-logro-comparado');
    assert(await bea.page.evaluate(() => document.elementFromPoint(innerWidth / 2, 4)?.matches('.over .backdrop')), 'its veil covers the list too');
    // closing it leaves you on the list, where you were
    await bea.page.keyboard.press('Escape');
    await both.waitFor({ state: 'detached' });
    assert(await all.getByRole('button', { name: /^Fiebre del ladrillo/ }).evaluate((e) => e === document.activeElement), 'back on the one that was open');
    await all.getByRole('button', { name: /^Ave nocturna/ }).click();
    await bea.page.getByRole('dialog', { name: 'Ave nocturna' }).getByText('Aún no lo tienes').waitFor();
    await bea.page.keyboard.press('Escape');
    await bea.page.keyboard.press('Escape');
    await all.waitFor({ state: 'detached' });
    // on your own, the ones you are near to open too (being near takes many games: only that is put in by hand)
    const near = (u) => u.pathname === '/api/me/profile';
    await bea.page.route(near, async (r) => { const res = await r.fetch(); await r.fulfill({ response: res, json: { ...(await res.json()), almost: [{ key: 'houses', value: 41, goal: 50 }] } }); });
    await bea.page.goto(`${BASE}/profile`);
    const almost = bea.page.getByRole('region', { name: 'Te falta poco' }).getByRole('button', { name: /^Fiebre del ladrillo/ });
    await almost.click();
    const nearest = bea.page.getByRole('dialog', { name: 'Fiebre del ladrillo' });
    await nearest.getByText('Nivel 1 de 3').waitFor();
    await look(bea.page, device, 'p3-te-falta-poco');
    await bea.page.keyboard.press('Escape');
    await nearest.waitFor({ state: 'detached' });
    assert(await almost.evaluate((e) => e === document.activeElement), 'back on the one that was open');
    await bea.page.unroute(near);
    // and the same on «Logros», with the whole list
    const list = (u) => u.pathname === '/api/me/achievements';
    await bea.page.route(list, async (r) => {
      const res = await r.fetch(), j = await res.json();
      for (const f of j.families) for (const i of f.items) if (i.key === 'houses') i.value = i.goals[i.level] - 1;
      await r.fulfill({ response: res, json: j });
    });
    await bea.page.goto(`${BASE}/achievements`);
    await bea.page.getByRole('region', { name: 'Te falta poco' }).getByRole('button', { name: /^Fiebre del ladrillo/ }).click();
    await bea.page.getByRole('dialog', { name: 'Fiebre del ladrillo' }).waitFor();
    await bea.page.keyboard.press('Escape');
    await bea.page.unroute(list);
    await bea.page.goto(`${BASE}/profile`);
    // and so do the ones of your showcase
    await bea.page.getByRole('region', { name: 'Vitrina' }).getByRole('button', { name: /^Fiebre del ladrillo/ }).click();
    await bea.page.getByRole('dialog', { name: 'Fiebre del ladrillo' }).waitFor();
    await bea.page.keyboard.press('Escape');
    // and seats her straight away in a room
    const id = await room(ana);
    await ana.page.goto(`${BASE}/games/${id}`);
    await ana.page.getByRole('button', { name: 'Invitar amistades' }).click();
    const sheet = ana.page.getByRole('dialog', { name: 'Invitar amistades' });
    await sheet.getByRole('checkbox', { name: /Bea/ }).check();
    await look(ana.page, device, 'p4-invitar-amistades');
    await sheet.getByRole('button', { name: /^Invitar/ }).click();
    await ana.page.locator('.players').getByText('Bea', { exact: true }).waitFor();
    await bea.page.goto(`${BASE}/`);
    await bea.page.locator('main').getByRole('link', { name: /Sala dos domingos.*Sala de espera/ }).click();
    await inRoom(bea.page, id);

    // the account: each page says what it is, marks itself in the menu and has a way back
    const { page } = ana;
    for (const [i, name] of ['Perfil', 'Logros', 'Ajustes', 'Cómo se juega', 'Buzón'].entries()) {
      await page.goto(`${BASE}/`);
      await page.locator('.account button.who').click();
      if (!i) await look(page, device, 'p5-menu');
      await page.locator('#account-menu').getByRole('link', { name: new RegExp(`^${name}`) }).click();
      await page.waitForURL((u) => u.pathname !== new URL(`${BASE}/`).pathname);
      await page.locator('main h1').first().waitFor();
      await look(page, device, `p6-${name.toLowerCase().normalize('NFD').replace(/[^a-z]+/g, '')}`);
      const at = page.url();
      await page.locator('main').getByRole('link', { name: /^Volver a/ }).first().click();
      await page.waitForURL((u) => u.href !== at);
      await page.locator('main h1').first().waitFor({ state: 'attached' });
    }
    // the profile is changed and it is seen at once
    await page.goto(`${BASE}/profile`);
    await page.getByRole('link', { name: /Editar/ }).first().click();
    if (device === 'phone') await page.getByRole('button', { name: /^Nombre/ }).click(); // a phone edits one thing at a time
    await page.getByLabel('Nombre visible').fill('Ana de Teis');
    await look(page, device, 'p7-editar');
    await page.getByRole('button', { name: /^Guardar/ }).first().click();
    await page.locator('.account').getByText('Ana de Teis').waitFor({ state: 'attached' });
  },

  /** the mailbox: what you leave there, its answer, the mark that tells you and what you take back */
  async mailbox(device) {
    const boss = await member(device, 'Ana'), { page } = await member(device, 'Bea');
    sql(`UPDATE users SET is_admin = 1 WHERE email = '${boss.email}'`);
    const { secret } = await api(boss.page, 'POST', '/me/2fa/setup', { password: PASSWORD });
    await api(boss.page, 'POST', '/me/2fa/enable', { code: totp(secret) });
    const idea = `Más casiñas en el ${device} ${Date.now()}`, open = async () => {
      await page.goto(`${BASE}/`);
      await page.locator('.account button.who').click();
      return page.locator('#account-menu').getByRole('link', { name: /^Buzón/ });
    };
    await (await open()).click();
    await page.getByText('Aún no has enviado nada.').waitFor();
    await page.getByRole('button', { name: 'Enviar', exact: true }).click();
    await page.getByText('Escribe algo antes de enviarlo.').waitFor();
    await page.getByText('Algo que me gusta', { exact: true }).click();
    await page.getByLabel('¿Qué te gusta?').fill(idea);
    // what is half written waits for you
    await page.goto(`${BASE}/friends`);
    await page.goto(`${BASE}/feedback`);
    assert(await page.getByLabel('¿Qué te gusta?').inputValue() === idea, 'the draft is still there');
    await page.route('**/api/feedback', (r) => r.request().method() === 'POST' ? r.abort() : r.continue());
    await page.getByRole('button', { name: 'Enviar', exact: true }).click();
    await page.locator('form .problem').waitFor();
    assert(await page.locator('form textarea[aria-invalid=true]').evaluate((el) => el === document.activeElement), 'and it goes to the box, where it is read out');
    assert(await page.getByLabel('¿Qué te gusta?').inputValue() === idea, 'a failure loses nothing');
    await page.unroute('**/api/feedback');
    await page.getByRole('button', { name: 'Enviar', exact: true }).click();
    await page.getByText('Recibido. ¡Gracias!').waitFor();
    assert(await page.getByLabel('¿Qué te gusta?').inputValue() === '', 'ready for another');
    await look(page, device, 'buzon-enviado');
    await page.getByLabel('¿Qué te gusta?').fill(`${idea}, y otra`);
    await page.getByRole('button', { name: 'Enviar', exact: true }).click();
    await page.getByText(`${idea}, y otra`).waitFor();

    // the administration sees in the menu that something waits, and it stays there until it is dealt with
    const waiting = async () => {
      const text = await boss.page.locator('#account-menu').getByRole('link', { name: /^Administración/ }).innerText();
      return Number(text.match(/\d+/)?.[0] ?? 0);
    };
    await boss.page.goto(`${BASE}/`);
    await boss.page.getByRole('button', { name: /por atender en Administración/ }).click();
    assert(await waiting() >= 2, 'both messages count');
    await look(boss.page, device, 'admin-menu');
    // it answers one and archives the other
    await boss.page.locator('#account-menu').getByRole('link', { name: /^Administración/ }).click();
    await boss.page.getByRole('button', { name: /en el buzón/ }).or(boss.page.getByRole('link', { name: /en el buzón/ })).first().click();
    const row = (text) => boss.page.locator('li', { has: boss.page.getByText(text, { exact: true }) });
    await row(idea).getByRole('button', { name: 'Contestar' }).click();
    await row(idea).getByLabel('Tu respuesta a Bea').fill('¡Qué bien!');
    await boss.page.getByText(/^(Los avisos de administración te llegan|Ahora mismo no te puede llegar)/).waitFor();
    await look(boss.page, device, 'admin-buzon');
    await row(idea).getByRole('button', { name: 'Enviar respuesta' }).click();
    await row(idea).waitFor({ state: 'detached' });
    await row(`${idea}, y otra`).getByRole('button', { name: 'Archivar' }).click();
    await row(`${idea}, y otra`).waitFor({ state: 'detached' });
    await boss.page.locator('.account button.who').click();
    // the other device writes meanwhile: the menu has to say what the tabs of this page add up to
    const inTabs = (await boss.page.locator('.tabline .count').allInnerTexts()).reduce((sum, n) => sum + Number(n), 0);
    assert(await waiting() === inTabs, 'dealt with: they go from the menu');
    await boss.page.keyboard.press('Escape');
    await boss.page.getByRole('button', { name: /^Contestados/ }).click();
    await row(idea).getByText('¡Qué bien!').waitFor();

    // the menu says there is an answer until it is read
    const entry = await open();
    assert(/nueva/.test(await entry.innerText()), 'the menu marks the answer');
    await entry.click();
    await page.getByText('Te han contestado').waitFor();
    await page.getByText('¡Qué bien!').waitFor();
    await look(page, device, 'buzon-respuesta');
    assert(!/nueva/.test(await (await open()).innerText()), 'read: the mark goes');
    await page.goto(`${BASE}/feedback`);
    const mine = page.locator('li', { has: page.getByText(idea, { exact: true }) });
    await mine.getByRole('button', { name: 'Borrar' }).click();
    await page.getByRole('alertdialog').getByRole('button', { name: 'Borrar' }).click();
    await mine.waitFor({ state: 'detached' });
  },

  // -------------------------------------------------------------- the boards' soundtracks
  /** the administration uploads tracks for two moments of a board; in a game each sounds in its own, and the rest keep the game's music */
  async soundtrack(device) {
    const boss = await member(device, 'Ana'), { page } = boss;
    sql(`UPDATE users SET is_admin = 1 WHERE email = '${boss.email}'`);
    const { secret } = await api(page, 'POST', '/me/2fa/setup', { password: PASSWORD });
    await api(page, 'POST', '/me/2fa/enable', { code: totp(secret) });
    // each device its own board: both walk at once
    const [board, name] = device === 'phone' ? ['usc', 'Campus USC'] : ['boyberry', 'BoyBerry'];
    sql(`DELETE c FROM soundtrack_chunks c JOIN soundtrack_tracks t ON t.id = c.track_id WHERE t.board_id = '${board}'`);
    sql(`DELETE FROM soundtrack_tracks WHERE board_id = '${board}'`);
    await page.goto(`${BASE}/admin?tab=soundtrack`);
    await page.getByRole('group', { name: 'Tablero' }).getByRole('button', { name: new RegExp(name) }).click();
    await page.getByRole('heading', { name, level: 3 }).waitFor();
    const moment = (x) => page.getByRole('group', { name: x, exact: true });
    const game = moment('Partida normal'), auction = moment('Puja abierta');
    const own = () => page.locator('.moment').getByText('suena la música del juego').count();
    assert(await own() === 6, 'the six moments, with the music of the game');
    await look(page, device, 'admin-banda-sonora-vacia');
    const cut = await page.locator('#tab-soundtrack').evaluate((el) => el.getBoundingClientRect().right - el.parentElement.getBoundingClientRect().right);
    assert(cut <= 1, `the open tab is whole in its row (${cut}px out)`);
    // silent, but MP3s all the same: frames of 128 kbit/s, 26 ms each
    const mp3 = (seconds) => Buffer.concat(Array(Math.round(seconds * 38.28)).fill(Buffer.concat([Buffer.from([0xff, 0xfb, 0x90, 0]), Buffer.alloc(413)])));
    const choose = async (where, ...files) => {
      const box = page.waitForEvent('filechooser');
      await where.getByRole('button', { name: /^Subir/ }).click();
      await (await box).setFiles(files.map(([name, buffer]) => ({ name, mimeType: 'audio/mpeg', buffer })));
    };
    await choose(game, ['Noite_curta.mp3', mp3(6)], ['foto.mp3', Buffer.from('not music at all')], ['Outra noite.mp3', mp3(16)], ['Ás présas.mp3', mp3(30)]);
    await page.getByText('3 pistas añadidas').waitFor();
    await game.getByRole('alert').getByText('foto.mp3').waitFor();
    assert(await game.getByText('Ese fichero no es una pista MP3 o M4A que se pueda usar.').count() === 1, 'what is not music is said');
    // the same, dragging: what goes over a moment marks it, a photo is named and the rest goes up, and outside nothing happens
    const drag = (where, types, files) => where.evaluate((el, [types, files]) => {
      const dt = new DataTransfer();
      for (const [name, bytes] of files) dt.items.add(new File([new Uint8Array(bytes)], name));
      return types.map((type) => el.dispatchEvent(new DragEvent(type, { dataTransfer: dt, bubbles: true, cancelable: true })));
    }, [types, files.map(([name, buffer]) => [name, [...buffer]])]);
    const songs = [['Muiñeira.mp3', mp3(5)], ['portada.jpg', Buffer.from('a photo')]];
    const night = moment('Noche de farolas');
    await drag(night, ['dragenter', 'dragover'], songs);
    await night.getByText('Suelta aquí').waitFor();
    await look(page, device, 'admin-banda-sonora-arrastrar');
    assert((await drag(page.locator('h1').first(), ['dragover', 'drop'], songs)).every((went) => !went), 'outside, the browser does not open it');
    await night.getByText('Suelta aquí').waitFor({ state: 'detached' });
    assert(await night.locator('li').count() === 0 && await page.locator('.going').count() === 0, 'nor is it uploaded');
    await drag(night, ['dragenter', 'dragover', 'drop'], songs);
    await night.locator('li', { hasText: 'Muiñeira' }).waitFor();
    await night.getByRole('alert').getByText('portada.jpg').waitFor();
    assert(await night.getByText('Suelta aquí').count() === 0 && await night.locator('li').count() === 1, 'one track, and the mark is gone');
    await night.getByRole('button', { name: /^Borrar\s+Muiñeira$/ }).click();
    await page.getByRole('alertdialog').getByRole('button', { name: 'Borrar' }).click();
    await night.locator('li').waitFor({ state: 'detached' });
    // hear one, another name, one that stays quiet for a while, and one to its own moment
    await game.getByRole('button', { name: 'Escuchar «Noite curta»' }).click();
    await game.getByText(/^0:0[1-5] de 0:06/).waitFor();
    await game.getByRole('button', { name: 'Parar «Noite curta»' }).click();
    await game.getByRole('button', { name: /^Renombrar\s+Noite curta$/ }).click();
    await game.getByLabel('Nombre de la pista').fill('Marea');
    await game.getByRole('button', { name: 'Guardar' }).click();
    await game.getByRole('combobox', { name: /^Suena en\s+Marea/ }).selectOption('En silencio');
    await game.locator('li.off', { hasText: 'Marea' }).waitFor();
    await game.getByRole('combobox', { name: /^Suena en\s+Marea/ }).selectOption('Partida normal');
    await game.locator('li:not(.off)', { hasText: 'Marea' }).waitFor();
    await game.getByRole('combobox', { name: /^Suena en\s+Ás présas/ }).selectOption('Puja abierta');
    await auction.locator('li', { hasText: 'Ás présas' }).waitFor();
    assert(await game.locator('li').count() === 2 && await own() === 4, 'it moved, and four moments are left without');
    await page.waitForFunction(() => document.activeElement?.tagName === 'SELECT' && document.activeElement.closest('li').textContent.includes('Ás présas'), null, { timeout: 3000 });
    await look(page, device, 'admin-banda-sonora');

    // a game of that board: whoever does not have the turn listens, on a page of their own
    const bea = await member(device, 'Bea');
    const id = await room(boss, { board_id: board });
    await api(bea.page, 'POST', `/games/${id}/join`, {});
    const started = await api(page, 'POST', `/games/${id}/start`);
    const [first, second] = started.participants.find((p) => p.id === started.current_participant_id).is_me ? [boss, bea] : [bea, boss];
    const me = started.participants.find((p) => p.name === second.name).engine_id;
    const ear = await second.page.context().newPage();
    await ear.addInitScript(() => {
      window.heard = [];
      window.songs = [];
      const Real = window.Audio;
      window.Audio = function () { const el = new Real(); window.heard.push(el); el.addEventListener('play', () => { const s = el.src.match(/tracks\/(\d+)/)?.[1]; if (s) window.songs.push(+s); }); return el; };
    });
    await ear.goto(`${BASE}/settings#p-play`);
    await ear.getByRole('checkbox', { name: 'Música de fondo' }).check();
    await ear.getByLabel('Volumen de la música').waitFor();
    const go = async () => { await ear.goto(`${BASE}/games/${id}`); await ear.getByRole('tab', { name: /Historial/ }).waitFor(); await readAdvice(ear); await ear.locator('h1').first().click(); };
    await go();
    const ids = Object.fromEntries((await api(page, 'GET', '/admin/soundtrack')).tracks.filter((x) => x.board_id === board).map((x) => [x.title, x.id]));
    const sounding = (song, from = 0) => ear.waitForFunction(([s, from]) => { const el = window.heard[0]; return el && !el.paused && el.src.endsWith(`/${s}/audio`) && el.currentTime >= from; }, [song, from], { timeout: 25000 });
    // both of the game, one after the other
    await ear.waitForFunction(() => new Set(window.songs).size === 2, null, { timeout: 25000 });
    assert(!(await ear.evaluate(() => window.songs)).includes(ids['Ás présas']), 'the one of the auctions is not heard in the game');
    await sounding(ids['Outra noite'], 3);
    // an auction opens: its own; answered, the game's goes on where it was
    const act = async (type) => api(first.page, 'POST', `/games/${id}/actions`, { type, version: (await api(first.page, 'GET', `/games/${id}`)).version });
    await throwing(first.page, [1, 2], () => act('roll'));
    await act('decline');
    await sounding(ids['Ás présas'], 1);
    const lot = ear.locator('.auction').first();
    await lot.getByRole('button', { name: /^Tu puja/ }).or(lot.getByRole('button', { name: 'Pasar' })).first().click();
    if (await lot.getByRole('button', { name: 'Pasar' }).count()) await lot.getByRole('button', { name: 'Pasar' }).click();
    await sounding(ids['Outra noite']);
    await ear.waitForFunction(() => window.heard[0].currentTime >= 3, null, { timeout: 1500 });
    // in jail there is none: the game's own music, and the player waits
    await api(second.page, 'POST', `/test/games/${id}/state`, { players: { [me]: { in_jail: true, position: 10 } } });
    await ear.waitForFunction(() => window.heard.length === 1 && window.heard[0].paused, null, { timeout: 15000 });

    // deleted: the game's own music everywhere
    for (const x of ['Marea', 'Outra noite', 'Ás présas']) {
      await page.getByRole('button', { name: new RegExp(`^Borrar\\s+${x}$`) }).click();
      await page.getByRole('alertdialog').getByRole('button', { name: 'Borrar' }).click();
      await page.locator('li', { hasText: x }).waitFor({ state: 'detached' });
    }
    assert(await own() === 6, 'back to the music of the game');
    await go();
    await ear.waitForTimeout(1500);
    assert(await ear.evaluate(() => window.heard.length === 0), 'without tracks no player is made');
  },

  // -------------------------------------------------------------- the administration
  /** looking after the accounts: the second step first, then finding, confirming, a report and the invitations */
  async admin(device) {
    const boss = await member(device, 'Ana'), { page } = boss;
    sql(`UPDATE users SET is_admin = 1 WHERE email = '${boss.email}'`);
    await page.goto(`${BASE}/admin`);
    await page.getByRole('heading', { name: 'Activa la verificación en dos pasos' }).waitFor();
    await page.getByRole('link', { name: 'Ir a Seguridad' }).waitFor();
    const { secret } = await api(page, 'POST', '/me/2fa/setup', { password: PASSWORD });
    await api(page, 'POST', '/me/2fa/enable', { code: totp(secret) });

    // somebody the message does not reach
    const name = device === 'phone' ? 'Brais' : 'Uxía'; // (both walk at once, and @brais finds @brais1 too)
    const late = await member(device, name);
    const { username } = await api(late.page, 'GET', '/me');
    await page.goto(`${BASE}/admin?tab=users`);
    await page.getByRole('button', { name: /^Sin confirmar/ }).click();
    await page.getByLabel('Buscar por nombre, @nick o correo').fill(`@${username}`);
    await page.getByRole('button', { name: 'Buscar', exact: true }).click();
    await page.getByText('1 de 1').waitFor();
    const row = page.locator('[data-user-row]');
    if (device === 'phone') await row.getByRole('button').click();
    await look(page, device, 'admin-cuenta-sin-confirmar');
    await page.getByRole('button', { name: 'Confirmar correo' }).click();
    await page.getByRole('alertdialog').getByRole('button', { name: 'Confirmar correo' }).click();
    await page.getByText('Correo confirmado', { exact: true }).waitFor();
    await page.getByText('No hay ninguna cuenta así.').waitFor(); // it has left this filter
    assert((await api(late.page, 'GET', '/me')).email_verified, 'confirmed');
    await page.goto(`${BASE}/admin?tab=users`);
    await page.getByText(/^\d+ de \d+$/).waitFor();
    await look(page, device, 'admin-cuentas');

    // «De la casa»: the administration gives it, and whoever has it decides if it is seen
    await page.getByLabel('Buscar por nombre, @nick o correo').fill(`@${username}`);
    await page.getByRole('button', { name: 'Buscar', exact: true }).click();
    await page.getByText('1 de 1').waitFor();
    if (device === 'phone') {
      await row.getByRole('button').click();
      await page.getByRole('checkbox', { name: /es «De la casa»$/ }).click();
    } else await row.getByRole('button', { name: /^Hacer de la casa/ }).click();
    await page.getByText(/ ya es «De la casa»$/).waitFor();
    await look(page, device, 'admin-de-la-casa');
    await late.page.goto(`${BASE}/profile`);
    await late.page.locator('.ribbon', { hasText: 'De la casa' }).waitFor();
    await look(late.page, device, 'perfil-de-la-casa');
    await late.page.goto(`${BASE}/profile/edit`);
    if (device === 'phone') await late.page.getByRole('button', { name: /^De la casa/ }).click();
    await late.page.getByRole('checkbox', { name: 'Mostrar «De la casa» en mi perfil' }).uncheck();
    await look(late.page, device, 'editar-de-la-casa');
    await late.page.getByRole('button', { name: /^Guardar/ }).first().click();
    await late.page.getByText('Guardado.', { exact: true }).waitFor();
    await late.page.goto(`${BASE}/profile`);
    await late.page.locator('main h1').first().waitFor();
    assert(!(await late.page.locator('.ribbon').count()), 'the ribbon is hidden');

    // from a report to the account it is about
    const uid = sql(`SELECT id FROM users WHERE email = '${late.email}'`).trim();
    sql(`INSERT INTO reports (reporter_id, target_kind, target_id, target_user_id, reason, status, created_at) SELECT id, 'user', ${uid}, ${uid}, 'insultos', 'open', NOW() FROM users WHERE email = '${boss.email}'`);
    await page.goto(`${BASE}/admin?tab=reports`);
    await page.locator('.report', { hasText: `@${username}` }).getByRole('button', { name: 'Ver su cuenta' }).click();
    await page.getByText('1 de 1').waitFor();
    await row.getByText(name, { exact: true }).waitFor();

    // an invitation that is taken back
    await page.goto(`${BASE}/admin?tab=invites`);
    await page.getByText('Aún no hay invitaciones.').or(page.locator('.rows li').first()).first().waitFor();
    await page.getByRole('button', { name: 'Crear invitación' }).click();
    await page.getByText('Invitación creada').waitFor();
    const first = page.locator('.rows li').first();
    const link = await first.getByRole('textbox').inputValue();
    await look(page, device, 'admin-invitaciones');
    await first.getByRole('button', { name: 'Anular' }).click();
    await page.getByRole('alertdialog').getByRole('button', { name: 'Anular' }).click();
    await page.getByText('Invitación anulada').waitFor();
    const visitor = await open(device);
    await visitor.goto(`${BASE}/invite/${new URL(link).pathname.split('/').pop()}`);
    await visitor.getByText('Esta invitación no vale').waitFor();
  },

  /** the bank plays for everybody: the administration puts the game on hold, and somebody comes back */
  async hold(device) {
    const boss = await member(device, 'Ana'), bea = await member(device, 'Bea'), cris = await member(device, 'Cris');
    sql(`UPDATE users SET is_admin = 1 WHERE email = '${boss.email}'`);
    const { secret } = await api(boss.page, 'POST', '/me/2fa/setup', { password: PASSWORD });
    await api(boss.page, 'POST', '/me/2fa/enable', { code: totp(secret) });
    const name = `Parada ${device} ${stamp}`, waiting = `Espera ${device} ${stamp}`, unwanted = `Sobra ${device} ${stamp}`;
    const id = await room(bea, { name: waiting });
    const gone = await room(bea, { name: unwanted });
    await api(cris.page, 'POST', `/games/${gone}/join`, {});

    // the rooms: one cannot start yet, another one is closed
    const rows = boss.page.locator('[data-game-row]');
    const unfold = (who) => rows.getByRole('button', { name: who }).click();
    await boss.page.goto(`${BASE}/admin?tab=games&filter=lobby`);
    await unfold(waiting);
    assert(await boss.page.getByRole('button', { name: 'Empezar partida' }).isDisabled(), 'one person alone cannot start');
    await unfold(unwanted);
    await boss.page.getByRole('button', { name: 'Cerrar sala' }).waitFor();
    await look(boss.page, device, 'admin-salas');
    await press(boss.page, 'Cerrar sala');
    await press(boss.page.getByRole('alertdialog').or(boss.page.getByRole('dialog')), 'Cerrar sala');
    await rows.filter({ hasText: unwanted }).waitFor({ state: 'detached' });
    await cris.page.goto(`${BASE}/games/${gone}`);
    await cris.page.getByRole('heading', { level: 1 }).waitFor();
    // and the other one, as soon as there are two
    await api(cris.page, 'POST', `/games/${id}/join`, {});
    await boss.page.reload();
    await unfold(waiting);
    await press(boss.page, 'Empezar partida');
    await press(boss.page.getByRole('alertdialog').or(boss.page.getByRole('dialog')), 'Empezar partida');
    await rows.filter({ hasText: waiting }).waitFor({ state: 'detached' });
    sql(`UPDATE games SET name = '${name}', paused_at = NULL WHERE public_id = '${id}'`);

    // on hold, from its row: the page of who plays says so, and the turns stay where they are. The seats
    // are put on autopilot together and the deadline far away, so that the worker does not play meanwhile
    sql(`UPDATE game_participants p JOIN games g ON g.id = p.game_id SET p.autopilot = 1, p.autopilot_since = UTC_TIMESTAMP(), g.turn_deadline = UTC_TIMESTAMP() + INTERVAL 1 HOUR WHERE g.public_id = '${id}'`);
    await boss.page.goto(`${BASE}/admin?tab=games&filter=active`);
    await rows.filter({ hasText: name }).getByText('Todo en automático').waitFor();
    await unfold(name);
    await press(boss.page, 'Pausar');
    await press(boss.page.getByRole('alertdialog').or(boss.page.getByRole('dialog')), 'Pausar');
    await rows.filter({ hasText: name }).getByText('En pausa', { exact: true }).waitFor();
    await boss.page.getByRole('button', { name: 'Reanudar' }).waitFor();
    await look(boss.page, device, 'admin-en-pausa');
    await bea.page.goto(`${BASE}/games/${id}`);
    await readAdvice(bea.page);
    await bea.page.getByText('Partida en pausa').first().waitFor();
    assert(await bea.page.getByRole('button', { name: /^Tirar/ }).count() === 0, 'nobody throws on hold');
    await look(bea.page, device, 'partida-en-pausa');
    await press(bea.page, 'Seguir jugando');
    await bea.page.getByRole('button', { name: 'Seguir jugando' }).waitFor({ state: 'detached' });
    const now = await api(bea.page, 'GET', `/games/${id}`);
    assert(!now.paused_at && !now.participants.find((p) => p.is_me).autopilot, 'it goes on, and she plays her own turns');
  },
};

/** with the registration closed: the codes come back, and the doors say «pide acceso» (one at a time: it is for everybody) */
async function closed(device) {
  const host = await member(device, 'Ana');
  const id = await room(host);
  registration(false);
  try {
    await host.page.goto(`${BASE}/games/${id}`);
    await host.page.getByRole('button', { name: 'Compartir enlace' }).click();
    const sheet = host.page.getByRole('dialog', { name: 'Compartir enlace' });
    await sheet.getByRole('button', { name: 'Crear invitación' }).click();
    const link = await sheet.getByLabel('Enlace de invitación').inputValue();
    await look(host.page, device, 'compartir-sala-cerrado');
    await host.page.goto(`${BASE}/games`);
    await host.page.getByRole('button', { name: /^Invitar a .* a la app$/ }).click();
    assert(/\/invite\/\w+/.test(await host.page.getByLabel('Enlace de invitación').inputValue()), 'a code to bring somebody');
    const page = await open(device);
    await page.goto(`${BASE}/games/${id}`);
    await page.getByRole('link', { name: 'Pide acceso' }).waitFor();
    await look(page, device, 'entrar-cerrado');
    await page.goto(`${BASE}/invite/${new URL(link).pathname.split('/').pop()}`);
    await signUp(page, 'Bea');
    await page.getByRole('button', { name: 'Ir a la partida' }).click();
    await inRoom(page, id);
  } finally {
    registration(true);
  }
}

// ---------------------------------------------------------------- run
const failed = [];
let walked = 0;
async function run(name, device, fn) {
  try {
    walked++;
    await fn(device);
    console.log(`✓ ${name} (${device})`);
  } catch (e) {
    failed.push(`${name} (${device}): ${e.message.split('\n').slice(0, 6).join('\n    ')}`);
    console.log(`✗ ${name} (${device})`);
  }
}
const list = Object.entries(flows).filter(([name]) => !ONLY || ONLY.includes(name));
// a few at a time: each one has its own people, and only the accounts per hour are shared
const queue = list.flatMap(([name, fn]) => Object.keys(DEVICES).map((d) => [name, d, fn])).filter((_, i) => i % PARTS === PART - 1);
await Promise.all(Array.from({ length: 3 }, async () => {
  for (let job; (job = queue.shift()); ) {
    sql('DELETE FROM rate_limit_hits');
    await run(...job);
  }
}));
if (PART === PARTS && (!ONLY || ONLY.includes('closed'))) for (const d of Object.keys(DEVICES)) { sql('DELETE FROM rate_limit_hits'); await run('closed', d, closed); }
await browser.close();
if (!walked) { console.error('nothing was walked: is the name in FLOWS right?'); process.exit(1); }
if (problems.length) console.error(`\n${problems.length} problems\n  - ${[...new Set(problems)].join('\n  - ')}`);
if (failed.length) console.error(`\n${failed.length} flows do not work\n  - ${failed.join('\n  - ')}`);
if (problems.length || failed.length) process.exit(1);
console.log('ALL GOOD');
