// End-to-end smoke test against the docker compose stack.
//   docker compose up -d && node e2e/smoke.mjs
// Needs: `npm ci` in e2e/ (playwright + axe), a Chromium for playwright, and `docker compose`
// for invitations / DB tweaks. Every screen is also checked with axe (WCAG 2.2 A/AA).
//   SMOKE_PARTS=game node e2e/smoke.mjs   only one part, or several with commas; all of them without it
// «game»: a game with its auction, trades and chat. «looks»: every theme, light and dark, big letters and
// contrast. «app»: everything around the game. Each one starts with the same three people in a game of theirs.
import { execSync } from 'node:child_process';
import { deflateSync } from 'node:zlib';
import { totp } from './totp.mjs';
import AxeBuilder from '@axe-core/playwright';
import { chromium, devices } from 'playwright';

const BASE = process.env.BASE_URL ?? 'http://localhost:8080';
const SHOTS = process.env.SHOTS_DIR ?? 'e2e/screenshots';
const sh = (cmd) => execSync(cmd, { encoding: 'utf8' });
const invite = () => sh('docker compose exec -T backend python -m ptaspoly_api.cli create-invite').match(/Code: (\S+)/)[1];
const sql = (q) => sh(`docker compose exec -T mariadb mariadb -uptaspoly -p"$\{MARIADB_PASSWORD:-ptaspoly-dev-password\}" ptaspoly -N -e "${q}"`);
const assert = (cond, msg) => { if (!cond) throw new Error('ASSERTION FAILED: ' + msg); };
const log = (msg) => console.log('✓ ' + msg);
const PARTS = process.env.SMOKE_PARTS?.split(',') ?? ['game', 'looks', 'app'];
if (PARTS.some((p) => !['game', 'looks', 'app'].includes(p))) throw new Error(`unknown SMOKE_PARTS: ${PARTS}`);
const part = (name) => PARTS.includes(name);

/** a small real PNG, made here (a coloured rectangle with a band): what Ana pastes in the chat */
function pngBuffer(width, height) {
  const crcTable = Array.from({ length: 256 }, (_, n) => {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    return c >>> 0;
  });
  const crc = (buf) => { let c = 0xffffffff; for (const b of buf) c = crcTable[(c ^ b) & 0xff] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
  const chunk = (type, data) => {
    const len = Buffer.alloc(4); len.writeUInt32BE(data.length);
    const body = Buffer.concat([Buffer.from(type, 'ascii'), data]);
    const sum = Buffer.alloc(4); sum.writeUInt32BE(crc(body));
    return Buffer.concat([len, body, sum]);
  };
  const header = Buffer.alloc(13);
  header.writeUInt32BE(width, 0); header.writeUInt32BE(height, 4);
  header[8] = 8; header[9] = 2; // 8 bits, RGB
  const rows = [];
  for (let y = 0; y < height; y++) {
    rows.push(0);
    for (let x = 0; x < width; x++) rows.push(...(y > height / 3 && y < (2 * height) / 3 ? [214, 158, 46] : [54, 108, 41]));
  }
  return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), chunk('IHDR', header),
    chunk('IDAT', deflateSync(Buffer.from(rows))), chunk('IEND', Buffer.alloc(0))]);
}

const axeFailures = [];
const axeChecked = new Set();
/** accessibility check of what is on screen now (each screen/theme combination once) */
async function axe(page, where) {
  if (axeChecked.has(where)) return;
  axeChecked.add(where);
  // axe reads colours and positions as they are on screen: wait until animations, the turn
  // strip lighting up and the money floats are gone (mid-fade they are transiently low-contrast)
  await page.locator('.layout[data-animating="true"]').waitFor({ state: 'detached', timeout: 20000 }).catch(() => {});
  await page.waitForFunction(() => !document.querySelector('.strip.lit, .float'), null, { timeout: 5000 }).catch(() => {});
  // a toast fading in, a sheet sliding up: every animation that ends has to be over (a toast's
  // countdown line runs for as long as the toast is there, and changes no colour)
  await page.waitForFunction(() => document.getAnimations().every((x) => x.playState !== 'running' || x.effect?.target?.matches('.bar') || x.effect?.getComputedTiming().iterations === Infinity), null, { timeout: 5000 }).catch(() => {});
  // from the top of the page: a square scrolled under the sticky header is not covered for real
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.waitForTimeout(350);
  const result = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
    .analyze();
  for (const v of result.violations) {
    if (v.id === 'target-size') {
      // say what is covering each target, to make the report actionable
      const covers = await page.evaluate((selectors) => selectors.map((sel) => {
        const el = document.querySelector(sel);
        if (!el) return `${sel}: gone`;
        const r = el.getBoundingClientRect();
        const top = document.elementsFromPoint(r.x + r.width / 2, r.y + r.height / 2)
          .filter((e) => e !== el && !el.contains(e)).slice(0, 2)
          .map((e) => `${e.tagName.toLowerCase()}.${[...e.classList].join('.')}`);
        return `${sel} covered by ${top.join(' > ') || 'nothing'}`;
      }), v.nodes.map((n) => n.target.join(' ')));
      axeFailures.push(`${where}: target-size details\n      ${covers.join('\n      ')}`);
    }
    const nodes = v.nodes.slice(0, 3).map((n) => `${n.target.join(' ')}${n.failureSummary ? ` [${n.failureSummary.split('\n').slice(1, 2).join('').trim()}]` : ''}`);
    axeFailures.push(`${where}: ${v.id} (${v.impact}) ${v.help}\n      ${nodes.join('\n      ')}`);
  }
}

sql('DELETE FROM rate_limit_hits'); // the test registers many accounts from one IP
const browser = await chromium.launch();
const stamp = Date.now();

const ADDRESS = { f: /En femenino/, m: /En masculino/, n: /Sin género/ };
const HOME_START = { f: 'comparte el enlace con tus amigas', m: 'comparte el enlace con tus amigos', n: 'comparte el enlace con tu gente' };
const INVITE_FRIEND = { f: 'Invitar a una amiga a la app', m: 'Invitar a un amigo a la app', n: 'Invitar a alguien a la app' };
async function newPlayer(name, device, address = 'f') {
  const ctx = await browser.newContext({ ...(device ? devices[device] : { viewport: { width: 1280, height: 900 } }), locale: 'es-ES' });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => console.error(`[${name}] page error:`, e.message));
  await page.goto(`${BASE}/invite/${invite()}`);
  await page.getByLabel('Nombre visible').waitFor();
  await axe(page, 'invite');
  await page.getByLabel('Nombre visible').fill(name);
  await page.getByLabel('Correo electrónico').fill(`${name.toLowerCase()}.${stamp}@example.com`);
  await page.getByLabel('Contraseña').fill('una frase bastante larga');
  await page.getByText('Fuerte. ¡Bien!').waitFor(); // strength hint while typing (#79)
  await page.getByRole('radio', { name: ADDRESS[address] }).check(); // how texts speak to you (#74)
  for (const box of await page.getByRole('checkbox').all()) await box.check(); // terms and 18+
  await page.getByRole('button', { name: 'Crear cuenta' }).click();
  await page.waitForURL(/\/welcome/);
  await axe(page, 'welcome');
  await page.locator('.practice').getByRole('button', { name: 'Ahora no' }).click();
  await page.waitForURL(new RegExp(`${BASE}/?$`));
  // home (v3): a new account has nobody in the square yet, and is told how to start; generic texts follow the form of address (#74)
  await page.getByRole('link', { name: 'Trae a tu gente' }).waitFor();
  await page.getByText(HOME_START[address]).waitFor({ timeout: 8000 });
  await axe(page, 'home (new account)');
  await page.getByRole('link', { name: 'Partidas', exact: true }).click();
  await page.waitForURL(/\/games$/);
  await page.getByRole('button', { name: INVITE_FRIEND[address] }).waitFor({ timeout: 8000 });
  await axe(page, 'games list (empty)');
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
const cris = await newPlayer('Cris', 'Pixel 7', 'm');
log('3 accounts registered through invitations');

await ana.page.getByRole('link', { name: /Nueva partida/ }).click();
await ana.page.getByLabel('Nombre de la partida').waitFor();
await axe(ana.page, 'new game');
await ana.page.getByLabel('Nombre de la partida').fill('Partida E2E');
await ana.page.getByRole('button', { name: 'Crear partida' }).click();
await ana.page.waitForURL(/\/games\/(?!new$)[\w-]+$/);
const gameUrl = ana.page.url();
await axe(ana.page, 'lobby');
for (const p of [bea, cris]) {
  await p.page.goto(gameUrl);
  await p.page.getByRole('button', { name: 'Unirme' }).click();
  await p.page.getByText(/^Esperando a que Ana/).waitFor();
}
// links copy with a button (#154)
{
  const page = bea.page;
  await page.context().grantPermissions(['clipboard-read', 'clipboard-write'], { origin: new URL(BASE).origin });
  const clip = () => page.evaluate(() => navigator.clipboard.readText());
  await page.getByRole('button', { name: 'Compartir enlace' }).click();
  await page.getByRole('dialog', { name: 'Compartir enlace' }).waitFor();
  await page.getByRole('button', { name: 'Copiar' }).first().click();
  await page.getByRole('button', { name: '¡Copiado!' }).waitFor();
  if ((await clip()) !== gameUrl) throw new Error(`room link not copied: ${await clip()}`);
  // one link for everybody while the registration is open (v3); the codes are walked in flows.mjs
  if ((await page.getByLabel('Enlace de la sala').inputValue()) !== gameUrl) throw new Error('copied link differs from the box');
  await page.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running' || a.effect?.getComputedTiming().iterations === Infinity));
  await axe(page, 'lobby: links');
  await page.getByRole('dialog').getByRole('button', { name: 'Cerrar' }).click();
  // the rules of this game, one touch away before it starts
  await page.getByRole('button', { name: 'Ver todas las reglas' }).click();
  await page.getByRole('dialog', { name: 'Reglas de esta partida' }).getByText('Manual completo').waitFor();
  await page.getByRole('dialog').getByRole('button', { name: 'Cerrar' }).click();
  log('room link copied to the clipboard');
}
// Ana's lobby updates by itself (live stream): no reload
await ana.page.getByText('Cris', { exact: true }).waitFor({ timeout: 8000 });
log('lobby updated live when the others joined');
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
    if (await bank.isVisible()) { await bank.click(); await p.page.getByRole('alertdialog').getByRole('button', { name: 'Que lo haga el banco' }).click(); }
    else if (await sale.isVisible() && (auction || !(await buy.isEnabled()))) { await sale.click(); auctioned = true; }
    else if (await buy.isVisible() && await buy.isEnabled()) await buy.click();
    else if (await roll.isVisible()) await roll.click();
    else if (await end.isVisible()) { await end.click(); break; }
    await p.page.waitForTimeout(1800); // animations: dice, hops, cards
  }
  return auctioned;
}

let auctionOpened = false;
for (let turn = 1; turn <= (part('game') ? 4 : 3); turn++) { // once each is enough for the other parts
  const p = await whoseTurn();
  const opened = await playTurn(p, { auction: !auctionOpened });
  auctionOpened ||= opened;
  if (turn === 1) {
    await p.page.screenshot({ path: `${SHOTS}/turn-${p.name}.png`, fullPage: true });
    await axe(p.page, 'game (default theme)');
  }
  log(`turn ${turn} played by ${p.name}${opened ? ' (sent a property to auction)' : ''}`);
}

if (part('game')) {
// the game screen on every device (iPhone, desktop, Pixel), whoever played turn 1
for (const [p, device] of [[ana, 'iphone'], [bea, 'desktop'], [cris, 'pixel']]) {
  await open(p, gameUrl);
  await axe(p.page, `game ${device}`);
}

// the header inside a game (proposal A): the game's name and round, and one strip that says whose turn it is
{
  const p = await whoseTurn();
  const other = [ana, bea, cris].find((x) => x !== p);
  for (const x of new Set([p, other, ana])) await open(x, gameUrl);
  const header = (x) => x.page.locator('header');
  await header(p).getByRole('heading', { level: 1 }).waitFor();
  // on a phone your money takes the place of the board's name (#310)
  for (const x of [p, other]) {
    const text = await header(x).innerText();
    assert(x.page.viewportSize().width < 600 ? /Ronda \d+/.test(text) : /Ronda \d+ · /.test(text), `the round in the header: ${text}`);
    assert(/[\d.]+ ptas/.test(text), `your money in the header: ${text}`);
  }
  await header(p).getByText(`Te toca, ${p.name}`).waitFor();
  await header(other).getByText(`Turno de ${p.name}`).waitFor();
  assert(await p.page.getByText('¡Te toca!', { exact: true }).count() === 0, '«Te toca» says it once, in the strip');
  // on a phone the strip stays in view down in the chat
  await ana.page.getByRole('tab', { name: 'Chat' }).click();
  await ana.page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
  const box = await ana.page.locator('header .strip').boundingBox();
  assert(box && box.y >= 0 && box.y < 200, 'the turn strip stays at the top while reading the chat');
  const cash = await ana.page.locator('header .bar-cash').boundingBox();
  assert(cash && cash.y >= 0 && cash.y < 200, 'your money stays at the top while reading the chat');
  await header(ana).getByRole('link', { name: 'Partidas' }).click();
  await ana.page.waitForURL(/\/games$/);
  log('game header: name, round, your money, «Te toca» once in the strip, still in view in the chat, and back to the list');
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
// #183: choose Bea by her piece, then 50 ptas with the + button (on a phone, in steps)
const tradeBox = ana.page.locator('.trades');
await axe(ana.page, 'trade form: who');
await tradeBox.getByRole('radio', { name: /Bea/ }).click();
for (let i = 0; i < 5; i++) await tradeBox.getByRole('button', { name: 'Añadir 10' }).first().click();
// new games want something from each side: 50 ptas for nothing is a gift, so she asks 10 back
const add10 = tradeBox.getByRole('button', { name: 'Añadir 10' });
if (await add10.count() > 1) {
  await tradeBox.getByText(/es un regalo, no un trato/).waitFor();
  assert(await tradeBox.getByRole('button', { name: /Enviar oferta/ }).isDisabled(), 'a one-sided trade cannot be sent');
  await add10.nth(1).click();
} else {
  await tradeBox.getByRole('button', { name: 'Siguiente' }).click();
  await add10.first().click();
}
await axe(ana.page, 'trade form');
for (let i = 0; i < 3 && await tradeBox.getByRole('button', { name: 'Siguiente' }).isVisible(); i++) {
  await tradeBox.getByRole('button', { name: 'Siguiente' }).click();
}
assert((await tradeBox.locator('.sum').innerText()).includes('50 ptas'), 'the summary says what you give');
await tradeBox.getByLabel('Nota (opcional)').fill('Para un café');
await tradeBox.getByRole('button', { name: /Enviar oferta/ }).click();
await ana.page.getByText('Oferta enviada').waitFor();
await open(bea, gameUrl);
await bea.page.getByRole('tab', { name: /Tratos/ }).click();
await bea.page.getByText('«Para un café»').waitFor();
await axe(bea.page, 'trades tab');
await bea.page.getByRole('button', { name: 'Aceptar' }).click();
// accepting asks first, explaining what changes hands
const dialog = bea.page.getByRole('alertdialog');
assert((await dialog.innerText()).includes('50 ptas'), 'trade confirmation says what you get');
await axe(bea.page, 'confirm dialog');
await dialog.getByRole('button', { name: 'Aceptar' }).click();
await bea.page.getByText('¡Intercambio hecho!').waitFor();
await bea.page.getByRole('tab', { name: 'Historial' }).click();
await bea.page.locator('.history').getByText(/Intercambiaste con Ana/).first().waitFor(); // personalised, once the history has it
log('trade offer proposed by Ana and accepted by Bea');

// ---------------------------------------------------------------- game wall (in-app only)
await open(ana, gameUrl);
await ana.page.getByRole('tab', { name: 'Chat' }).click();
await ana.page.getByLabel('Escribe en el chat').fill('¿Alguien me vende #Teis? <b>no es html</b>');
await ana.page.getByRole('button', { name: 'Enviar' }).click();
await ana.page.locator('.wall li').first().waitFor();
// the chat on a phone is one screen: the box to write stays in view, above the bars at the bottom,
// and only the messages scroll (it used to fall under the bars, with a scroll inside a scroll)
{
  await ana.page.waitForTimeout(600);
  const fit = await ana.page.evaluate(() => {
    const box = document.querySelector('#wall-text').getBoundingClientRect();
    const bars = [...document.querySelectorAll('.tabs, .actionbar')].map((e) => e.getBoundingClientRect().top);
    return { top: Math.round(box.top), bottom: Math.round(box.bottom), limit: Math.round(Math.min(innerHeight, ...bars)) };
  });
  assert(fit.top >= 0 && fit.bottom <= fit.limit + 1, `chat: the box to write is in view on a phone ${JSON.stringify(fit)}`);
  log('chat on a phone: one screen, the box to write in view');
}
// #266: no keyboard help on a phone (you send with the button), only who reads it and what is left
{
  const help = await ana.page.locator('#wall-help').innerText();
  assert(help.includes('caracteres') && !help.includes('Intro'), `chat on a phone: no keyboard help (${help})`);
}
await open(bea, gameUrl);
const wallTab = bea.page.getByRole('tab', { name: /Chat/ });
assert((await wallTab.innerText()).includes('1'), 'unread message counter on the wall tab');
await wallTab.click();
const firstMessage = bea.page.locator('.wall li').first();
await firstMessage.waitFor();
assert((await firstMessage.innerText()).includes('<b>no es html</b>'), 'messages are plain text');
assert(await firstMessage.locator('button.chip', { hasText: 'Teis' }).count() === 1, '#Teis becomes a square chip');
await axe(bea.page, 'wall');
assert((await bea.page.locator('#wall-help').innerText()).includes('Intro para enviar, Mayús+Intro para cambiar de línea.'),
  'chat on a computer: the keyboard help is there (#266)');
log('wall message posted by Ana, unread for Bea, plain text with a square chip');

// ---------------------------------------------------------------- pictures in the chat (#253)
// Ana pastes one (Ctrl+V), takes it away, pastes it again and sends it alone; then chooses another
// with the button (as on a phone) and sends it with a text. Bea sees both and opens one big.
{
  const png = pngBuffer(96, 64);
  const anaWrite = ana.page.getByLabel('Escribe en el chat');
  const paste = () => ana.page.evaluate((b64) => {
    const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
    const data = new DataTransfer();
    data.items.add(new File([bytes], 'captura.png', { type: 'image/png' }));
    document.querySelector('#wall-text').dispatchEvent(new ClipboardEvent('paste', { clipboardData: data, bubbles: true, cancelable: true }));
  }, png.toString('base64'));
  const draft = ana.page.getByRole('group', { name: 'Imagen que vas a enviar' });
  await anaWrite.focus();
  await paste();
  await draft.getByRole('img').waitFor();
  await axe(ana.page, 'wall: picture to send');
  await draft.getByRole('button', { name: 'Quitar la imagen' }).click();
  await draft.waitFor({ state: 'detached' });
  await paste();
  await draft.getByRole('img').waitFor();
  assert(await ana.page.getByRole('button', { name: 'Enviar' }).isEnabled(), 'a picture can go alone, without text');
  await ana.page.getByRole('button', { name: 'Enviar' }).click();
  // not before confirming the address (v3): the picture stays there, to be sent afterwards
  await ana.page.getByText('Confirma tu correo para enviar imágenes.').waitFor();
  sql(`UPDATE users SET email_verified_at = UTC_TIMESTAMP(), verify_by = NULL WHERE email = 'ana.${stamp}@example.com'`);
  await ana.page.getByRole('button', { name: 'Enviar' }).click();
  await draft.waitFor({ state: 'detached' });
  const [chooser] = await Promise.all([
    ana.page.waitForEvent('filechooser'),
    ana.page.getByRole('button', { name: 'Añadir una imagen' }).click()
  ]);
  await chooser.setFiles({ name: 'tablero.png', mimeType: 'image/png', buffer: png });
  await draft.getByRole('img').waitFor();
  await anaWrite.fill('Mirad cómo va el tablero');
  await ana.page.getByRole('button', { name: 'Enviar' }).click();
  await ana.page.locator('.wall li', { hasText: 'Mirad cómo va el tablero' }).locator('img').waitFor();
  log('chat: Ana pastes a picture, removes it, sends one alone and another chosen with the button, with text');

  await open(bea, gameUrl);
  await bea.page.getByRole('tab', { name: /Chat/ }).click();
  const thumbs = bea.page.getByRole('button', { name: 'Ver en grande la imagen de Ana' });
  await thumbs.nth(1).waitFor();
  assert(await thumbs.count() === 2, 'Bea sees both pictures');
  const shown = await thumbs.last().locator('img').evaluate(async (img) => {
    await img.decode();
    const res = await fetch(img.src, { credentials: 'same-origin' });
    return { alt: img.alt, w: img.naturalWidth, h: img.naturalHeight, type: res.headers.get('content-type'), cache: res.headers.get('cache-control') };
  });
  assert(shown.alt === 'Imagen de Ana' && shown.w === 96 && shown.h === 64, `the picture loads, with its alt and size ${JSON.stringify(shown)}`);
  assert(['image/webp', 'image/jpeg'].includes(shown.type) && shown.cache.startsWith('private'), `shrunk and private ${JSON.stringify(shown)}`);
  await axe(bea.page, 'wall: pictures');
  await thumbs.last().click();
  const big = bea.page.getByRole('dialog', { name: 'Imagen de Ana' });
  await big.waitFor();
  assert(await bea.page.evaluate(() => document.activeElement?.textContent?.includes('Cerrar')), 'the big picture takes the focus (on «Cerrar»)');
  await axe(bea.page, 'wall: picture big');
  await bea.page.keyboard.press('Escape');
  await big.waitFor({ state: 'detached' });
  assert(await thumbs.last().evaluate((el) => el === document.activeElement), 'Escape closes it and gives the focus back');
  log('chat: Bea sees the pictures (private, shrunk, with alt) and opens one big in a dialog; Escape closes it');
  // whatever you send is in view, even if you were reading old messages; someone else's does not move you (#343)
  const chat = (page) => page.locator('.wall ol');
  const inView = (page, text) => page.waitForFunction((text) => {
    const list = document.querySelector('.wall ol'), li = [...list.children].find((x) => x.textContent.includes(text));
    if (!li) return false;
    const a = list.getBoundingClientRect(), b = li.getBoundingClientRect();
    return b.bottom <= a.bottom + 1 && b.bottom > a.top;
  }, text, { timeout: 5000 });
  const say = async (who, text) => {
    await who.page.getByLabel('Escribe en el chat').fill(text);
    await who.page.getByRole('button', { name: 'Enviar' }).click();
    await who.page.locator('.wall li', { hasText: text }).waitFor();
  };
  for (let i = 1; i <= 6; i++) await say(ana, `Mensaje largo ${i}: ${'bla '.repeat(30)}`);
  await inView(ana.page, 'Mensaje largo 6');
  await bea.page.locator('.wall li', { hasText: 'Mensaje largo 6' }).waitFor();
  await inView(bea.page, 'Mensaje largo 6'); // she was at the end: she follows it
  assert(await chat(bea.page).evaluate((el) => el.scrollHeight > el.clientHeight + 80), 'the chat has more messages than fit');
  await chat(bea.page).evaluate((el) => { el.scrollTop = 0; });
  await bea.page.waitForTimeout(200);
  await say(ana, 'Bea está leyendo lo de antes');
  await bea.page.locator('.wall li', { hasText: 'Bea está leyendo lo de antes' }).waitFor();
  await bea.page.waitForTimeout(300);
  assert(await chat(bea.page).evaluate((el) => el.scrollTop < 5), 'reading old messages, a new one does not move the list');
  await say(bea, 'Ya voy, ya voy');
  await inView(bea.page, 'Ya voy, ya voy');
  log('chat: your own message is always in view; the others only when you were at the end');
}
// the box to write is chosen in Ajustes (bar or card); Intro sends and Mayús+Intro starts a new line
await bea.page.goto(`${BASE}/settings#p-play`);
// two pictures to choose from, each a radio with its name
const boxes = bea.page.getByRole('group', { name: 'Caja para escribir en el chat' });
await boxes.getByRole('radio').first().waitFor();
assert(await boxes.getByRole('radio').count() === 2, 'the chat box is chosen from two pictures');
await boxes.locator('label', { hasText: 'Carta' }).click();
await bea.page.waitForTimeout(400);
await open(bea, gameUrl);
await bea.page.getByRole('tab', { name: /Chat/ }).click();
await bea.page.locator('form.compose.cardbox').waitFor();
const write = bea.page.getByLabel('Escribe en el chat');
await write.fill('Yo no');
await write.press('Shift+Enter');
await write.pressSequentially('la vendo');
assert((await write.inputValue()) === 'Yo no\nla vendo', 'Mayús+Intro is a new line in the box');
await write.press('Enter');
await bea.page.locator('.wall li', { hasText: 'la vendo' }).waitFor();
assert((await write.inputValue()) === '', 'Intro sends and empties the box');
await axe(bea.page, 'wall: card box');
log('chat: the card box from Ajustes; Intro sends, Mayús+Intro starts a new line');

// #217: «@» opens a list of the people of the game (a combobox); Ana, on her phone, taps Bea in it
{
  const nickOf = (who) => sql(`SELECT username FROM users WHERE email = '${who}.${stamp}@example.com'`).trim();
  const [anaAt, beaAt] = [nickOf('ana'), nickOf('bea')];
  await open(ana, gameUrl);
  await ana.page.getByRole('tab', { name: /Chat/ }).click();
  const anaBox = ana.page.getByRole('combobox', { name: 'Escribe en el chat' });
  await anaBox.pressSequentially(`Te la compro, @${beaAt.slice(0, 2)}`);
  const list = ana.page.getByRole('listbox', { name: 'Personas de la partida' });
  await list.waitFor();
  assert(await anaBox.getAttribute('aria-expanded') === 'true', 'the box says the list is open');
  const option = list.getByRole('option', { name: new RegExp(`Bea.*@${beaAt}`) });
  assert(await option.getAttribute('aria-selected') === 'true', 'the first match is the active option');
  assert(await list.getByRole('option', { name: /Ana/ }).count() === 0, 'you are not in your own list');
  await axe(ana.page, 'wall: mention list');
  // a phone takes the focus and its keyboard away after a touch, unless the page keeps the touch for itself (#383)
  await ana.page.evaluate(() => addEventListener('touchend', (e) => { window.keptTouch = e.defaultPrevented; }, { once: true }));
  await option.tap();
  assert(await ana.page.evaluate(() => window.keptTouch) && await anaBox.evaluate((el) => el === document.activeElement), 'choosing with a finger leaves the keyboard open');
  assert((await anaBox.inputValue()) === `Te la compro, @${beaAt} `, 'choosing puts «@nick » in the text');
  assert(await list.count() === 0 && await anaBox.getAttribute('aria-expanded') === 'false', 'the list closes');
  await anaBox.press('Enter');
  const sent = ana.page.locator('.wall li', { hasText: 'Te la compro' });
  await sent.waitFor();
  assert(await sent.locator('.mention').count() === 1, 'the mention is a tag in the message');
  // Bea sees the mention marked as hers (a frame, and «te menciona» for screen readers);
  // with a keyboard, Escape closes the list and Intro chooses instead of sending
  await open(bea, gameUrl);
  await bea.page.getByRole('tab', { name: /Chat/ }).click();
  const mine = bea.page.locator('.wall li', { hasText: 'Te la compro' }).locator('.mention.you');
  await mine.waitFor();
  assert((await mine.textContent()).includes(`@${beaAt}`) && (await mine.textContent()).includes('te menciona'), 'a mention of you says so');
  const beaBox = bea.page.getByRole('combobox', { name: 'Escribe en el chat' });
  await beaBox.pressSequentially('Vale, @');
  await bea.page.getByRole('listbox', { name: 'Personas de la partida' }).waitFor();
  assert((await bea.page.locator('#wall-help').innerText()).includes('↑↓ para elegir'), 'with the list open, the keyboard help is about it');
  await axe(bea.page, 'wall: mention of you, and the list');
  await beaBox.press('Escape');
  assert(await bea.page.getByRole('listbox').count() === 0, 'Escape closes the list');
  await beaBox.fill('');
  await beaBox.pressSequentially(`@${anaAt.slice(0, 2)}`);
  await bea.page.getByRole('option', { name: new RegExp(`@${anaAt}`) }).waitFor();
  await beaBox.press('Enter');
  assert((await beaBox.inputValue()) === `@${anaAt} `, 'with the list open, Intro chooses instead of sending');
  await beaBox.fill('');
  log('chat: «@» lists the people of the game, a tap or Intro puts «@nick », and the mention is marked for whoever it names');
}

// background music (off by default): a box with its sentence under it and, once on, a volume slider
await bea.page.goto(`${BASE}/settings#p-play`);
const music = bea.page.getByRole('checkbox', { name: /^Música de fondo/ });
await music.waitFor();
assert(!(await music.isChecked()), 'background music is off by default');
assert(await bea.page.getByRole('slider', { name: 'Volumen de la música' }).count() === 0, 'no volume slider while the music is off');
await music.check();
const volume = bea.page.getByRole('slider', { name: 'Volumen de la música' });
await volume.waitFor();
await volume.fill('30');
await bea.page.getByText('30 %', { exact: true }).waitFor();
await savedPrefs(bea.page, { music: true, music_volume: 30 });
await axe(bea.page, 'settings: background music');
// in a game it starts on the first tap and changes with the moment; no errors on the way
const consoleErrors = [];
// a resource that fails to load is the network's business, not the music's
const onConsole = (m) => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) consoleErrors.push(m.text()); };
const onPageError = (e) => consoleErrors.push(e.message);
bea.page.on('console', onConsole);
bea.page.on('pageerror', onPageError);
// counts the oscillators made, to know the music is really being played (it makes several every beat)
await bea.ctx.addInitScript(() => {
  window.__oscillators = 0;
  const make = BaseAudioContext.prototype.createOscillator;
  BaseAudioContext.prototype.createOscillator = function () { window.__oscillators++; return make.call(this); };
});
await open(bea, gameUrl);
await bea.page.getByRole('tab', { name: 'Historial' }).click(); // the first tap: now the audio may start
await bea.page.waitForTimeout(2500);
const oscillators = await bea.page.evaluate(() => window.__oscillators);
assert(oscillators > 20, `the music plays after the first tap (${oscillators} oscillators)`);
await bea.page.getByRole('tab', { name: /Propiedades/ }).click();
await bea.page.waitForTimeout(500);
// how many are made in this many ms: the music makes dozens, a sound effect only a few
const made = async (ms) => {
  const from = await bea.page.evaluate(() => window.__oscillators);
  await bea.page.waitForTimeout(ms);
  return (await bea.page.evaluate(() => window.__oscillators)) - from;
};
// leaving the game (inside the app) goes on with the menus' piece (#314)
await bea.page.getByRole('link', { name: 'Partidas', exact: true }).click();
await bea.page.waitForURL(/\/games$/);
await bea.page.waitForTimeout(2200); // the crossfade
const inMenus = await made(2000);
assert(inMenus > 15, `the menus have music too (${inMenus} oscillators)`);
// and it fades out on the pages that are open to everyone, such as the help
await bea.page.getByRole('contentinfo').getByRole('link', { name: 'Cómo se juega' }).click();
await bea.page.waitForURL(/\/help/);
await bea.page.waitForTimeout(2200);
const inHelp = await made(1000);
assert(inHelp < 8, `no music in the help (${inHelp} oscillators)`);
bea.page.off('console', onConsole);
bea.page.off('pageerror', onPageError);
assert(consoleErrors.length === 0, `no console errors with the music on: ${consoleErrors.join(' | ')}`);
log('background music: off by default, a box and a volume slider in Ajustes, in a game and in the menus, silent in the help, no console errors');

// the same account on two devices (#324): the settings come with it, and neither undoes the other's
{
  const ctx = await browser.newContext({ ...devices['iPhone 13'], locale: 'es-ES' });
  const phone = await ctx.newPage();
  await phone.goto(`${BASE}/login`);
  await phone.getByLabel('Correo electrónico').fill(`bea.${stamp}@example.com`);
  await phone.getByLabel('Contraseña').fill('una frase bastante larga');
  await phone.getByRole('button', { name: 'Entrar', exact: true }).click();
  await phone.waitForURL((u) => !u.pathname.startsWith('/login'));
  // applied just by signing in: Bea turned the music on a moment ago, on the computer
  const kept = () => phone.evaluate(() => JSON.parse(localStorage.getItem('ptaspoly.ui') ?? '{}'));
  assert((await kept()).music === true, 'a new device takes the settings on signing in, without reloading');
  await bea.page.goto(`${BASE}/settings#p-appearance`);
  await bea.page.getByRole('group', { name: 'Claro u oscuro' }).waitFor();
  await phone.goto(`${BASE}/settings#p-appearance`);
  await pick(phone, 'Claro u oscuro', 'Oscuro');
  await savedPrefs(phone, { dark: 'dark' });
  // the computer still has the page from before: it saves only what is touched there
  await pick(bea.page, 'Tamaño de letra', 'Grande');
  await savedPrefs(bea.page, { text: 'large', dark: 'dark' });
  // and on coming back to it, it shows what the phone changed
  await bea.page.waitForTimeout(3100);
  await bea.page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
  await bea.page.waitForFunction(() => document.documentElement.dataset.mode === 'dark');
  assert(await bea.page.getByRole('radio', { name: 'Oscuro', exact: true }).isChecked(), 'Ajustes, open, shows it too');
  await pick(bea.page, 'Tamaño de letra', 'Normal');
  await pick(bea.page, 'Claro u oscuro', 'Automático');
  await savedPrefs(bea.page, { text: 'normal', dark: 'auto' });
  await ctx.close();
  log('settings on two devices: applied on signing in, only what is touched is saved, and refreshed on coming back');
}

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
} // part «game»

// ---------------------------------------------------------------- themes and language
const themes = [['Casiña', 'casina'], ['Burbuja', 'burbuja'], ['Rúa', 'rua'], ['Tradicional', 'tradicional']];
/** chooses one of the options of a group in Ajustes (radios with their name in sight) */
async function pick(page, group, name) {
  const g = page.getByRole('group', { name: group });
  await g.locator('label', { has: page.getByRole('radio', { name, exact: true }) }).click(); // its box, like a person: the radio itself is not drawn
  if (!(await g.getByRole('radio', { name, exact: true }).isChecked())) throw new Error(`«${name}» was not chosen in «${group}»`);
}
/** waits until the account has these preferences (they are saved in the background) */
async function savedPrefs(page, want) {
  const url = `${new URL(BASE).pathname.replace(/\/$/, '')}/api/me`;
  for (let i = 0; i < 50; i++) {
    const prefs = await page.evaluate(async (u) => (await (await fetch(u, { credentials: 'same-origin' })).json()).ui_prefs, url).catch(() => null);
    if (prefs && Object.entries(want).every(([k, v]) => prefs[k] === v)) return;
    await page.waitForTimeout(100);
  }
  throw new Error(`preferences not saved: ${JSON.stringify(want)}`);
}
// an answer in the suggestion box, for the screens that show it
sql(`INSERT INTO feedback (user_id, kind, text, status, reply, created_at, closed_at) SELECT id, 'idea', 'Más casiñas', 'answered', 'Lo apuntamos', NOW(), NOW() FROM users WHERE email = 'bea.${stamp}@example.com'`);
if (part('looks')) {
// a street for each of them, whatever the dice gave: the property cards are looked at in every theme
await ana.page.evaluate(async (id) => {
  const call = (path, body) => fetch(`/api${path}`, { method: body ? 'POST' : 'GET', credentials: 'same-origin', headers: { 'X-Requested-With': 'ptaspoly', 'Content-Type': 'application/json' }, body: body && JSON.stringify(body) }).then((r) => { if (!r.ok) throw new Error(`${path}: ${r.status}`); return r.json(); });
  const { state } = await call(`/games/${id}`);
  const busy = new Set(Object.values(state.auctions ?? {}).map((a) => a.square));
  const free = Object.keys(state.properties).filter((s) => !state.properties[s].owner && !busy.has(s)).slice(-state.players.length);
  await call(`/test/games/${id}/state`, { properties: Object.fromEntries(state.players.map((p, i) => [free[i], { owner: p.id }])) });
}, gameUrl.split('/').pop());
// each person keeps the theme on their own account, so Ana (phone) and Bea (desktop) go side by side
await Promise.all([ana, bea].map(async (p) => {
  for (const [label, key] of themes) {
    for (const mode of ['light', 'dark']) {
      // the address opens the section we need: a page of its own on a phone
      await p.page.goto(`${BASE}/settings#p-appearance`);
      await p.page.getByRole('heading', { name: 'Apariencia', exact: true }).waitFor();
      await p.page.getByRole('radio', { name: new RegExp(label) }).click();
      await pick(p.page, 'Claro u oscuro', mode === 'dark' ? 'Oscuro' : 'Claro');
      // saved on the account before leaving: the next page takes the account's preferences
      await savedPrefs(p.page, { theme: key, dark: mode });
      if (p === bea) {
        await axe(p.page, `settings ${key}/${mode}`);
        // the mailbox, with an answer that has just arrived
        sql(`UPDATE feedback SET read_at = NULL WHERE user_id = (SELECT id FROM users WHERE email = 'bea.${stamp}@example.com')`);
        await p.page.goto(`${BASE}/feedback`);
        await p.page.getByText('Te han contestado').waitFor();
        await axe(p.page, `mailbox ${key}/${mode}`);
        // the BoyBerry brings its own colours to every theme (#251)
        await p.page.goto(`${BASE}/boards/boyberry`);
        await p.page.getByRole('img', { name: 'BoyBerry' }).waitFor();
        await axe(p.page, `BoyBerry board ${key}/${mode}`);
      }
      await open(p, gameUrl);
      const root = await p.page.evaluate(() => ({ ...document.documentElement.dataset }));
      assert(root.skin === key && root.mode === mode, `theme ${key}/${mode} applied`);
      const device = p === ana ? 'mobile' : 'desktop';
      await p.page.screenshot({ path: `${SHOTS}/theme-${key}-${mode}-${device}.png`, fullPage: p === ana });
      await axe(p.page, `game ${key}/${mode} ${device}`);
      if (p === bea) {
        // what is a button looks like one: «Abandonar partida» is outlined in the danger colour, with its warning icon
        await p.page.getByRole('tab', { name: 'Jugadoras' }).click();
        const look = await p.page.getByRole('button', { name: 'Abandonar partida' }).evaluate((b) => {
          const s = getComputedStyle(b);
          return { bg: s.backgroundColor, width: parseFloat(s.borderTopWidth), edge: s.borderTopColor, ink: s.color, icon: !!b.querySelector('svg') };
        });
        assert(look.width >= 2 && look.edge === look.ink && look.icon && look.bg === 'rgba(0, 0, 0, 0)',
          `«Abandonar partida» is a red outlined button with its icon in ${key}/${mode}: ${JSON.stringify(look)}`);
        await p.page.getByRole('tab', { name: 'Propiedades' }).click();
        await axe(p.page, `properties ${key}/${mode}`);
        // the same as cards (#184): they are paper, which in Tradicional keeps dark ink in the dark
        const me = `${BASE}/api/me`;
        await p.page.route(me, async (route) => {
          if (route.request().method() !== 'GET') return route.continue();
          const res = await route.fetch(), body = await res.json();
          await route.fulfill({ response: res, json: { ...body, ui_prefs: { ...body.ui_prefs, props_view: 'cards' } } });
        });
        await p.page.reload();
        await p.page.getByRole('tab', { name: 'Propiedades' }).click();
        await p.page.locator('.view.cards .deed.paper').first().waitFor();
        await axe(p.page, `property cards ${key}/${mode}`);
        await p.page.unroute(me);
        await p.page.getByRole('tab', { name: 'Historial' }).click();
        await axe(p.page, `history ${key}/${mode}`);
      }
    }
  }
}));
log('four themes in light and dark applied, captured and checked with axe (mobile and desktop)');
} // part «looks»

if (part('app')) {

// ---------------------------------------------------------------- home: her people in the square and O Xornal (v3)
await bea.page.goto(`${BASE}/`);
await bea.page.getByRole('heading', { level: 1, name: /^Buen(os|as) (días|tardes|noches), Bea$/ }).waitFor();
await bea.page.getByRole('heading', { name: 'O Xornal', exact: true }).waitFor();
// whoever sits at a table with her is there, friends or not; with no friendship, their link goes to the game they share
await bea.page.getByRole('region', { name: 'Tu gente' }).getByRole('link', { name: /^Ana/ }).waitFor();
assert(/\/games\//.test(await bea.page.getByRole('region', { name: 'Tu gente' }).getByRole('link', { name: /^Ana/ }).getAttribute('href')), 'no profile of someone who is not a friend');
assert(await bea.page.getByRole('navigation', { name: 'Empezar a jugar' }).getByRole('link').count() === 2, 'new game and find a game');
await axe(bea.page, 'home');
{
  // a reaction: one each, it can be changed and taken off (the news depend on the dice: only if there is one that is not hers)
  const buttons = bea.page.locator('.react').first().getByRole('button');
  if (await buttons.count()) {
    await buttons.nth(0).click();
    await bea.page.locator('.react').first().locator('button[aria-pressed="true"]', { hasText: '1' }).waitFor();
    await buttons.nth(1).click();
    await bea.page.locator('.react').first().getByRole('button', { name: 'Jajá: 1', pressed: true }).waitFor();
    assert(await bea.page.locator('.react').first().locator('button[aria-pressed="true"]').count() === 1, 'one reaction each');
    await axe(bea.page, 'home with a reaction');
    await buttons.nth(1).click();
    await bea.page.locator('.react').first().getByRole('button', { name: 'Jajá', exact: true, pressed: false }).waitFor();
    log('O Xornal: react, change it and take it off');
  }
}
log('home: her people in the square, her turns and O Xornal');

// ---------------------------------------------------------------- free properties, square chips, autopilot
await bea.page.goto(`${BASE}/settings`);
await bea.page.getByRole('radio', { name: /Tradicional/ }).click();
await pick(bea.page, 'Claro u oscuro', 'Automático');
// the bar (#299): the coin is Home, a section says where you are, and «Volver» always leads to the same place
{
  const bar = bea.page.getByRole('banner').getByRole('navigation', { name: 'Secciones' });  // Ajustes has its own
  const back = (name) => bea.page.locator('main').getByRole('link', { name, exact: true });
  await bar.getByRole('link', { name: 'Partidas', exact: true }).waitFor();
  assert(await bar.getByRole('link').count() === 3, 'Inicio, Partidas and the friends: boards are seen while creating a game');
  await bea.page.goto(`${BASE}/boards`);
  await bea.page.waitForURL(/\/games\/new$/);
  await bar.locator('[aria-current]').waitFor();
  assert(await bar.locator('[aria-current]').innerText() === 'Partidas', 'an old link to the boards lands on the new game, inside Partidas');
  for (const [path, name] of [['/games/new', 'Volver a Partidas'], ['/games/public', 'Volver a Partidas'], ['/boards/usc', 'Volver a Nueva partida'], ['/settings', 'Volver a Inicio'], ['/profile', 'Volver a Inicio'], ['/profile/edit', 'Volver a Perfil'], ['/achievements', 'Volver a Perfil'], ['/help', 'Volver a Inicio'], ['/news', 'Volver a Inicio'], ['/privacy', 'Volver a Inicio']]) {
    await bea.page.goto(`${BASE}${path}`);
    await back(name).waitFor();
    assert(await back(name).count() === 1, `one «${name}» in ${path}`);
  }
  await back('Volver a Inicio').click();
  await bea.page.getByRole('heading', { name: 'O Xornal', exact: true }).waitFor();
  await bea.page.goto(`${BASE}/games/new`);
  await back('Volver a Partidas').click();
  await bea.page.getByRole('heading', { level: 1, name: 'Tus partidas' }).waitFor();
  await bar.getByRole('link', { name: 'Inicio', exact: true }).click();
  await bea.page.getByRole('heading', { name: 'O Xornal', exact: true }).waitFor();
  log('the bar: Home is the coin, the sections say where you are, and «Volver» goes to Partidas, Inicio or the game being created');
}
// the account menu (#111): profile, settings and sign out; Escape closes it and gives the focus back
await bea.page.goto(`${BASE}/`);
const menuButton = bea.page.getByRole('button', { name: /menú de tu cuenta$/ });
await menuButton.click();
await bea.page.getByRole('link', { name: 'Ajustes' }).waitFor();
// «Novedades» is in the account menu only while a version is unread; the release notes are always in the footer
const unread = await bea.page.evaluate(async (api) => (await (await fetch(`${api}/me`, { credentials: 'include' })).json()).news.length, `${new URL(BASE).pathname.replace(/\/$/, '')}/api`);
assert((await bea.page.locator('#account-menu').getByRole('link', { name: /^Novedades/ }).count()) === (unread ? 1 : 0), `«Novedades» in the menu only while unread (${unread})`);
assert(await bea.page.locator('footer').getByRole('link', { name: 'Notas de versión' }).count() === 1, 'the footer links the release notes');
await axe(bea.page, 'account menu open');
await bea.page.keyboard.press('Escape');
await bea.page.getByRole('link', { name: 'Ajustes' }).waitFor({ state: 'hidden' });
assert(await menuButton.evaluate((b) => b === document.activeElement), 'Escape gives the focus back to the menu button');
await menuButton.click();
await bea.page.getByRole('link', { name: 'Perfil' }).click();
await bea.page.getByRole('heading', { level: 1, name: 'Bea' }).waitFor();
await axe(bea.page, 'your profile (desktop)');
// old links to moved sections land in Settings
await bea.page.goto(`${BASE}/`);
await bea.page.goto(`${BASE}/profile#p-security`);
await bea.page.waitForURL(/\/settings#p-security$/, { waitUntil: 'commit' });
await bea.page.goto(`${BASE}/profile`);
// the router must be up before the hash changes, or nobody hears it
await bea.page.getByRole('heading', { level: 1, name: 'Bea' }).waitFor();
await bea.page.evaluate(() => { location.hash = '#p-notifications'; });
await bea.page.waitForURL(/\/settings#p-notifications$/, { waitUntil: 'commit' });
await bea.page.goto(`${BASE}/profile`);
await bea.page.getByRole('link', { name: 'Editar perfil' }).click();
await bea.page.getByRole('heading', { level: 1, name: 'Editar perfil' }).waitFor();
log('account menu: open, Escape, profile; old links go to Settings');
// #74 and #111: @nick checked while typing, pronouns and form of address, then seen by the others in the game
const beaNick = `bea_${String(stamp).slice(-8)}`;
const nickField = bea.page.getByLabel('Nombre de usuario');
assert(/^bea\d*$/.test(await nickField.inputValue()), 'a @nick is suggested from the name');
const anaNick = sql(`SELECT username FROM users WHERE email = 'ana.${stamp}@example.com'`).trim();
await nickField.fill(anaNick);
await bea.page.getByText(`@${anaNick} ya lo tiene otra persona.`).waitFor();
const suggestion = bea.page.getByRole('button', { name: /^Usar @/ }).first();
await suggestion.waitFor();
await axe(bea.page, 'profile: @nick taken, with suggestions');
await suggestion.click();
await bea.page.getByText(/está libre\.$/).waitFor();
await nickField.fill('admin');
await bea.page.getByText('Ese nombre está reservado. Prueba con otro.').waitFor();
await nickField.fill('a b');
await bea.page.getByText('Solo letras sin tildes, números y _.').waitFor();
await nickField.fill(beaNick);
await bea.page.getByText(`@${beaNick} está libre.`).waitFor();
assert(await bea.page.locator('.mine').getByText(`@${beaNick}`).count() === 1, 'how the others see you, live');
await bea.page.getByLabel('Pronombres (opcional)').fill('ella');
await pick(bea.page, /hablemos de ti/, 'En femenino');
await bea.page.getByLabel('Tu frase (opcional)').fill('Compro primero y pregunto después.');
await bea.page.getByRole('radio', { name: 'La ría' }).check();
assert(await bea.page.locator('.mine').getByText('«Compro primero y pregunto después.»').count() === 1, 'the phrase, live');
await bea.page.getByText('Cambios sin guardar').waitFor();
await bea.page.getByRole('button', { name: 'Guardar', exact: true }).click();
await bea.page.getByText('Guardado').first().waitFor();
assert(await bea.page.getByText('Cambios sin guardar').count() === 0, 'the bar to save goes once saved');
await axe(bea.page, 'profile with identity');
// her profile, as her friends will see it: numbers, last games, what they see, and the deed to share
await bea.page.locator('main').getByRole('link', { name: 'Volver a Perfil' }).click();
await bea.page.getByText('«Compro primero y pregunto después.»').waitFor();
await bea.page.locator('.tiles').getByText(/partidas? jugadas?/).waitFor();
await bea.page.getByRole('button', { name: /^Lo ven tus amistades/ }).click();
{
  const seen = bea.page.getByRole('dialog', { name: 'Lo que ven tus amistades' });
  await seen.getByRole('checkbox', { name: 'Tus últimas partidas' }).uncheck();
  await bea.page.getByText('Guardado').first().waitFor();
  await axe(bea.page, 'profile: what your friends see');
  await seen.getByRole('button', { name: 'Cerrar' }).click();
  await bea.page.getByText('Ocultas tus últimas partidas.').waitFor();
  await bea.page.getByRole('button', { name: 'Compartir' }).click();
  const deed = bea.page.getByRole('dialog', { name: 'Compartir tu escritura' });
  const picture = deed.getByRole('img', { name: /^Escritura de propiedad de Bea\. «Compro primero y pregunto después\.»\. Partidas jugadas: \d+/ });
  await picture.waitFor();
  assert(await picture.evaluate(async (i) => { await i.decode(); return i.naturalWidth; }) === 1080, 'the picture is drawn');
  const [file] = await Promise.all([bea.page.waitForEvent('download'), deed.getByRole('link', { name: 'Guardar' }).click()]);
  assert(file.suggestedFilename() === `ptaspoly-${beaNick}.png`, `the deed is kept as a file (${file.suggestedFilename()})`);
  await axe(bea.page, 'profile: share your deed');
  await deed.getByRole('button', { name: 'Cerrar' }).click();
  log('profile: phrase, cover, hidden parts and the deed as a picture');
}
// an achievement: waiting to be claimed, its prize tried on and worn, and the showcase
{
  const p = bea.page, id = sql(`SELECT id FROM users WHERE email = 'bea.${stamp}@example.com'`).trim();
  sql(`DELETE FROM achievements WHERE user_id = ${id} AND achievements.key = 'night_owl'`);
  sql(`INSERT INTO achievements VALUES (NULL, ${id}, 'night_owl', 1, NOW(), NOW(), NULL, 0, NULL)`);
  await p.goto(`${BASE}/profile`);
  await p.getByRole('link', { name: /^Ver tus logros/ }).click();
  await p.getByRole('heading', { level: 1, name: 'Logros' }).waitFor();
  const medal = p.locator('.line + .grid').getByRole('button', { name: /^Ave nocturna/ });
  await medal.waitFor();
  await axe(p, 'achievements');
  await medal.click();
  await axe(p, 'achievement: to claim');
  await p.getByRole('dialog', { name: 'Ave nocturna' }).getByRole('button', { name: 'Reclamar' }).click();
  const prize = p.getByRole('dialog', { name: 'Farolas de noche' });
  await prize.getByRole('button', { name: 'Ponérmela' }).waitFor();
  await axe(p, 'achievement: trying on its prize');
  await prize.getByRole('button', { name: 'Ponérmela' }).click();
  await prize.waitFor({ state: 'detached' });
  assert(sql(`SELECT cover FROM users WHERE id = ${id}`).trim() === 'farolas', 'the cover that was won is worn');
  await p.goto(`${BASE}/profile`);
  await p.getByRole('heading', { name: 'Vitrina', exact: true }).waitFor();
  await axe(p, 'your profile with achievements');
  log('achievements: claim one, wear its prize, and the showcase');
}
await open(ana, gameUrl);
// on a phone «Jugadoras» is not a tab (#151): the money under the board opens the detail
await ana.page.locator('button.strip').click();
const playersSheet = ana.page.getByRole('dialog', { name: 'Jugadoras' });
await playersSheet.getByText(`@${beaNick}`).waitFor();
assert(await playersSheet.getByText('· ella').count() > 0, 'pronouns shown next to the name');
await axe(ana.page, 'players sheet (phone)');
await ana.page.keyboard.press('Escape');
await playersSheet.waitFor({ state: 'detached' });
log('@nick, pronouns and form of address saved and shown to the others');
// «Reglas»: on a narrow phone a book in the header opens what is special about this game
await ana.page.setViewportSize({ width: 360, height: 740 });
await ana.page.waitForTimeout(200);
{
  const rulesBtn = ana.page.locator('header').getByRole('button', { name: 'Reglas', exact: true });
  assert(await rulesBtn.isVisible(), 'a «Reglas» button in the header at 360 px');
  await rulesBtn.click();
  const sheet = ana.page.getByRole('dialog', { name: 'Reglas de esta partida' });
  await sheet.waitFor();
  assert(await sheet.getByText(/por turno$/).count() === 1, 'the time per turn is there');
  assert(await sheet.getByRole('link', { name: 'Manual completo' }).isVisible(), 'and the way to the manual');
  await axe(ana.page, '«Reglas» sheet (360 px)');
  await ana.page.keyboard.press('Escape');
  await sheet.waitFor({ state: 'detached' });
  assert(await ana.page.evaluate(() => document.activeElement?.textContent?.trim()) === 'Reglas', 'Escape gives focus back to «Reglas»');
}
await ana.page.setViewportSize({ width: 390, height: 664 }); // back to the iPhone 13
log('«Reglas»: the rules of this game in a sheet, from the header on a phone');
} // part «app»

if (part('looks')) {
// very large text on a phone: the game still fits the width and passes axe (#79)
await ana.page.goto(`${BASE}/settings#p-appearance`);
await pick(ana.page, 'Tamaño de letra', 'Muy grande');
await open(ana, gameUrl);
const sideways = await ana.page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
assert(sideways <= 1, `no sideways scrolling with very large text (${sideways}px)`);
await ana.page.screenshot({ path: `${SHOTS}/game-xlarge-text-phone.png` });
await axe(ana.page, 'game with very large text (phone)');
await ana.page.goto(`${BASE}/settings#p-appearance`);
await pick(ana.page, 'Tamaño de letra', 'Normal');
log('very large text: game fits a phone and passes axe');
// high contrast (#79), in light and dark: applied, and the game still passes axe
for (const mode of ['light', 'dark']) {
  await bea.page.goto(`${BASE}/settings#p-appearance`);
  await pick(bea.page, 'Claro u oscuro', mode === 'dark' ? 'Oscuro' : 'Claro');
  const box = bea.page.getByLabel(/Alto contraste/);
  if (!(await box.isChecked())) await box.check();
  await open(bea, gameUrl);
  assert(await bea.page.evaluate(() => document.documentElement.dataset.contrast) === 'more', 'high contrast applied');
  await bea.page.screenshot({ path: `${SHOTS}/game-high-contrast-${mode}.png` });
  await axe(bea.page, `game in high contrast (${mode})`);
}
await bea.page.goto(`${BASE}/settings#p-appearance`);
await bea.page.getByLabel(/Alto contraste/).uncheck();
await pick(bea.page, 'Claro u oscuro', 'Claro');
log('high contrast in light and dark: applied and passes axe');
} // part «looks»

if (part('app')) {
await open(bea, gameUrl);
await bea.page.getByRole('tab', { name: 'Propiedades' }).click();
await bea.page.getByRole('radio', { name: /Libres/ }).click();
assert(await bea.page.getByText(/Precio: \d+/).first().isVisible(), 'free properties listed with their price');
log('free properties listed');
await bea.page.getByRole('tab', { name: 'Historial' }).click();
const chip = bea.page.locator('.history button.chip').first();
if (await chip.count()) {
  await chip.click();
  await bea.page.getByRole('dialog').waitFor();
  await axe(bea.page, 'square sheet from a chip');
  await bea.page.getByRole('dialog').getByRole('button', { name: 'Cerrar' }).click();
  log('square chip in the history opens the square');
}
await bea.page.getByRole('tab', { name: 'Jugadoras' }).click();
await bea.page.getByLabel('Jugar en automático').check();
await bea.page.getByText('En automático').first().waitFor();
// the screen answers at once; the row may land a moment later
const beaAutopilot = () => sql("SELECT autopilot FROM game_participants p JOIN users u ON u.id = p.user_id WHERE u.display_name = 'Bea' ORDER BY p.id DESC LIMIT 1").trim();
for (let i = 0; i < 20 && beaAutopilot() !== '1'; i++) await bea.page.waitForTimeout(250);
assert(beaAutopilot() === '1', 'autopilot stored');
await bea.page.getByLabel('Jugar en automático').uncheck();
log('autopilot switched on and off without leaving the game');

await bea.page.goto(`${BASE}/settings#p-appearance`);
await bea.page.getByRole('radio', { name: /Burbuja/ }).click();
await open(bea, gameUrl);
await bea.page.screenshot({ path: `${SHOTS}/theme-burbuja-desktop.png` });

await cris.page.goto(`${BASE}/settings`);
await cris.page.getByRole('heading', { name: 'Ajustes', exact: true }).waitFor();
await axe(cris.page, 'settings');
// on a phone, an index that says how each thing is set; each row opens its own page, and «Volver» and the
// browser's back both return to the index, to the row you came from
{
  const p = cris.page;
  const index = p.locator('main').getByRole('navigation', { name: /Secciones/ });
  assert(await index.getByRole('link').count() === 7, 'the profile and six sections');
  await index.getByText('Tradicional, letra normal, castellano').waitFor();
  assert(await p.locator('#p-security').count() === 0, 'no section is open yet');
  await index.getByRole('link', { name: /^Seguridad/ }).click();
  const title = p.getByRole('heading', { level: 1, name: 'Seguridad' });
  await title.waitFor();
  await p.waitForFunction(() => document.activeElement?.tagName === 'H1');
  assert(p.url().endsWith('#p-security'), 'the address keeps the section');
  await axe(p, 'settings: security (phone)');
  await p.goBack();
  await p.waitForFunction(() => document.activeElement?.id === 'row-security');
  await index.getByRole('link', { name: /^Avisos/ }).click();
  await p.getByRole('heading', { level: 1, name: 'Avisos' }).waitFor();
  // a notice is saved as soon as it is touched, and only that one
  await p.locator('summary', { hasText: 'Amistades' }).click();
  await p.getByRole('checkbox', { name: 'Te piden amistad: Push' }).uncheck();
  await p.getByRole('status').getByText('Guardado').waitFor();
  await p.locator('summary', { hasText: '3 por push' }).waitFor();
  await axe(p, 'settings: notices (phone)');
  // quiet hours too; an old link to them lands on this page
  await p.getByRole('checkbox', { name: 'Horas de silencio' }).check();
  await p.getByLabel('Desde').fill('22:30');
  await p.getByLabel('Desde').blur();
  await p.waitForTimeout(500);
  await p.locator('main').getByRole('link', { name: 'Volver a Ajustes' }).click();
  await index.getByText(/Silencio de 22:30 a 08:00/).waitFor();
  await p.goto(`${BASE}/`);
  await p.goto(`${BASE}/settings#p-quiet`);
  await p.getByRole('heading', { level: 1, name: 'Avisos' }).waitFor();
  assert(await p.getByRole('checkbox', { name: 'Horas de silencio' }).isChecked(), 'the quiet hours stay on');
  await p.locator('summary', { hasText: 'Amistades' }).click();
  assert(!(await p.getByRole('checkbox', { name: 'Te piden amistad: Push' }).isChecked()), 'and the notice stays off');
  log('settings on a phone: an index with how each thing is, a page per section, and everything saved by itself');
}
// the profile on a phone: a row for each thing, each with its sheet; any colour is possible
{
  const p = cris.page;
  await p.goto(`${BASE}/profile`);
  await p.getByRole('heading', { level: 1, name: 'Cris' }).waitFor();
  await axe(p, 'your profile (phone)');
  await p.goto(`${BASE}/profile/edit`);
  await axe(p, 'profile: edit (phone)');
  const row = p.getByRole('button', { name: /^Ficha y color/ });
  await row.click();
  const sheet = p.getByRole('dialog', { name: 'Ficha y color' });
  await sheet.getByLabel(/El color que quieras/).fill('#a0355e');
  await sheet.getByRole('radio', { name: 'Faro' }).click();
  await axe(p, 'profile: token and colour (phone)');
  await sheet.getByRole('button', { name: 'Guardar' }).click();
  await sheet.waitFor({ state: 'detached' });
  await row.getByText('Faro').waitFor();
  assert(sql(`SELECT avatar_color FROM users WHERE email = 'cris.${stamp}@example.com'`).trim() === '#a0355e', 'a colour of your own is saved');
  assert(await row.evaluate((b) => b === document.activeElement), 'closing the sheet gives the focus back to its row');
  // closing without saving changes nothing
  await p.getByRole('button', { name: /^Nombre/ }).click();
  const name = p.getByRole('dialog', { name: 'Nombre' });
  await name.getByLabel('Nombre visible').fill('Otra');
  await name.getByRole('button', { name: 'Cerrar' }).click();
  await name.waitFor({ state: 'detached' });
  await p.getByRole('button', { name: /^Nombre Cris/ }).waitFor();
  log('profile on a phone: rows with sheets, a colour of your own, and closing without saving leaves it as it was');
}
await cris.page.goto(`${BASE}/settings#p-language`);
await pick(cris.page, 'Idioma', 'Galego');
await cris.page.getByRole('status').getByText('Gardado').waitFor().catch(async (e) => { await cris.page.screenshot({ path: `${SHOTS}/fail-profile.png`, fullPage: true }); throw e; });
await open(cris, gameUrl);
await cris.page.getByRole('tab', { name: 'Historial' }).click();
assert((await cris.page.locator('.history').innerText()).includes('Quenda de'), 'history in Galician');
log('language switched to Galician');

// ---------------------------------------------------------------- a board before playing, from the new game
{
  await ana.page.goto(`${BASE}/games/new`);
  await ana.page.getByRole('radio', { name: /Campus USC/ }).check();
  await ana.page.getByRole('link', { name: /^Ver el tablero Campus USC/ }).click();
  await ana.page.waitForURL(/\/boards\/usc$/);
  await ana.page.getByRole('heading', { name: 'Calles' }).waitFor();
  assert(await ana.page.getByRole('link', { name: 'Campus USC (Santiago)' }).getAttribute('aria-current') === 'page', 'the board shown is marked in the tabs');
  await ana.page.getByRole('button', { name: /^Rúa do Franco/ }).first().click();
  const sheet = ana.page.getByRole('dialog');
  await sheet.getByText('Con piso universitario').waitFor();
  assert(await sheet.getByRole('button', { name: /^(Comprar|Construir|Hipotecar)/ }).count() === 0, 'no actions on a board preview');
  await axe(ana.page, 'boards: title deed');
  await sheet.getByRole('button', { name: 'Cerrar' }).click();
  await ana.page.getByText(/^Cartas de Botellón/).click();
  await ana.page.getByText(/Mercado de Abastos/).first().waitFor();
  await axe(ana.page, 'boards: cards open');
  await ana.page.getByRole('link', { name: 'Crear partida con este tablero' }).click();
  await ana.page.waitForURL(/\/games\/new\?board=usc$/);
  await ana.page.getByLabel('Nombre de la partida').waitFor();
  await ana.page.waitForTimeout(300);
  assert(await ana.page.getByRole('radio', { name: /Campus USC/ }).isChecked(), '«Crear partida con este tablero» picks that board');
  log('a board before playing: the USC board with its deeds and cards, and back to create a game on it');
  // after four casiñas: a church in the Diócesis, a piso universitario on the campus (each board's voice)
  await ana.page.goto(`${BASE}/boards/default`);
  // the whole row opens the deed, not only the name: a tap on its arrow will do
  await ana.page.getByRole('button', { name: /^Rúa das Monxas/ }).first().waitFor();
  // (a tap at that spot: the name's button stretches over the row, so it is what gets the tap)
  const go = ana.page.locator('tr.opens', { hasText: 'Rúa das Monxas' }).first().locator('td.go');
  await go.scrollIntoViewIfNeeded();
  const arrow = await go.boundingBox();
  await ana.page.mouse.click(arrow.x + arrow.width / 2, arrow.y + arrow.height / 2);
  await ana.page.getByRole('dialog').getByText('Con iglesia').waitFor();
  await ana.page.getByRole('dialog').getByRole('button', { name: 'Cerrar' }).click();
  log('a board before playing: the Diócesis builds churches, the campus pisos universitarios');
}

// ---------------------------------------------------------------- another board
await ana.page.goto(`${BASE}/games/new`);
await ana.page.getByLabel('Nombre de la partida').waitFor();
await ana.page.getByRole('radio', { name: /Campus USC/ }).check();
await axe(ana.page, 'new game: board picker');
// the pace fills the time per turn and the rounds; «Así queda» says what was chosen
await ana.page.getByRole('radio', { name: /^Muy rápida/ }).check();
assert(/15 min por turno, 40 rondas/.test(await ana.page.getByRole('region', { name: 'Así queda' }).innerText()), 'the pace to play it in one sitting');
await ana.page.getByRole('radio', { name: /^Rápida/ }).check();
await ana.page.getByRole('checkbox', { name: /Noche de farolas/ }).check();
const sumText = await ana.page.getByRole('region', { name: 'Así queda' }).innerText();
assert(/1 h por turno, sin límite de rondas/.test(sumText) && /Noche de farolas/.test(sumText), `the summary follows the choices: ${sumText}`);
await ana.page.getByRole('radio', { name: /^Normal/ }).check();
await ana.page.getByRole('checkbox', { name: /Noche de farolas/ }).uncheck();
log('new game: pace presets and house rules switches, with the summary');
await ana.page.getByLabel('Nombre de la partida').fill('Na USC');
await ana.page.getByRole('button', { name: 'Crear partida' }).click();
await ana.page.waitForURL(/\/games\/(?!new$)[\w-]+$/);
const uscUrl = ana.page.url();
await bea.page.goto(uscUrl);
await bea.page.getByRole('button', { name: 'Unirme' }).click();
await ana.page.getByText('Bea', { exact: true }).waitFor({ timeout: 8000 });
await ana.page.getByRole('button', { name: 'Empezar partida' }).click();
await ana.page.getByRole('tab', { name: 'Historial' }).waitFor();
await dismiss(ana.page);
assert(await ana.page.getByRole('button', { name: /^Matrícula/ }).count() === 1, 'USC board in play');
log('game created on the USC board');

// public rooms (#34): anyone can find the room in «Buscar partida» and join; the creator can take someone out
{
  const room = `Sala abierta ${String(stamp).slice(-5)}`;
  await ana.page.goto(`${BASE}/games/new`);
  await ana.page.getByLabel('Nombre de la partida').fill(room);
  await ana.page.getByRole('radio', { name: /^Cualquiera/ }).check();
  await ana.page.getByRole('button', { name: 'Crear partida' }).click();
  await ana.page.waitForURL(/\/games\/(?!new$)[\w-]+$/);
  await ana.page.getByText('Pública', { exact: true }).waitFor();
  await bea.page.goto(`${BASE}/games`);
  await bea.page.getByRole('link', { name: 'Buscar partida' }).first().click();
  await bea.page.getByRole('heading', { name: 'Buscar partida' }).waitFor();
  await bea.page.getByRole('heading', { name: room }).waitFor();
  await axe(bea.page, 'find a game');
  // filters (PC layout): another board hides the room, «Todas» brings it back
  const filters = bea.page.getByRole('group', { name: 'Filtrar salas' });
  await filters.getByRole('button', { name: 'Con plazas' }).click();
  assert(await filters.getByRole('button', { name: 'Con plazas' }).getAttribute('aria-pressed') === 'true', 'the «with seats» filter is on');
  await bea.page.getByRole('heading', { name: room }).waitFor();
  const card = bea.page.getByRole('listitem').filter({ has: bea.page.getByRole('heading', { name: room }) });
  const itsBoard = (await card.locator('.meta > span').first().textContent()).trim();
  const names = (await filters.getByRole('button').allTextContents()).map((s) => s.trim());
  const other = names.find((n) => !['Todas', 'Con plazas', itsBoard].includes(n));
  if (other) {
    await filters.getByRole('button', { name: other, exact: true }).click();
    await bea.page.getByRole('heading', { name: room }).waitFor({ state: 'detached' });
    await filters.getByRole('button', { name: 'Todas' }).click();
    await bea.page.getByRole('heading', { name: room }).waitFor();
  }
  await filters.getByRole('button', { name: 'Con plazas' }).click();
  await bea.page.getByRole('button', { name: `Unirme a ${room}` }).click();
  await bea.page.getByText(/^Esperando a que Ana/).waitFor();
  await ana.page.getByText('Bea', { exact: true }).waitFor({ timeout: 8000 });
  await axe(ana.page, 'lobby: public room');
  await ana.page.getByRole('button', { name: 'Quitar a Bea de la sala' }).click();
  await ana.page.getByRole('alertdialog').getByRole('button', { name: 'Quitar' }).click();
  await ana.page.getByRole('button', { name: /^Quitar a / }).waitFor({ state: 'detached' });
  await bea.page.goto(`${BASE}/games/public`);
  await bea.page.getByRole('heading', { name: 'Buscar partida' }).waitFor();
  await bea.page.waitForTimeout(500);
  assert(await bea.page.getByRole('heading', { name: room }).count() === 0, 'a removed player no longer sees the room');
  log('public room: found in «Buscar partida», joined, and the creator took her out for good');
}

// bots (#250): the creator seats one in a free seat, takes it out (no question asked) and seats another
{
  await bea.page.goto(`${BASE}/games/new`);
  await bea.page.getByLabel('Nombre de la partida').fill('Con un bot');
  await bea.page.getByRole('button', { name: 'Crear partida' }).click();
  await bea.page.waitForURL(/\/games\/(?!new$)[\w-]+$/);
  const badge = bea.page.locator('.players .tag', { hasText: 'bot' });
  await bea.page.getByRole('button', { name: 'Añadir bot' }).click();
  await badge.waitFor();
  await axe(bea.page, 'lobby: with a bot');
  await bea.page.screenshot({ path: `${SHOTS}/lobby-bot.png`, fullPage: true });
  await bea.page.getByRole('button', { name: /^Quitar a / }).click();
  await badge.waitFor({ state: 'detached' });
  await bea.page.getByRole('button', { name: 'Añadir bot' }).click();
  await badge.waitFor();
  // a person and a bot can start. It waits: the button is off while the bot is being saved, and its badge can come first
  await bea.page.getByRole('button', { name: 'Empezar partida' }).click({ trial: true, timeout: 10000 });
  log('lobby: a bot added, taken out and added again');
}

await cris.page.goto(`${BASE}/help`);
await cris.page.waitForTimeout(500);
{
  // the manual's drawings: one picture each for a screen reader, with a real description
  const drawings = cris.page.locator('main .md [role="img"][aria-label]:not(.fig *)');
  await drawings.first().waitFor();
  assert(await drawings.count() === 9, `nine drawings in the manual: ${await drawings.count()}`);
}
await axe(cris.page, 'help (gl)');
await cris.page.goto(`${BASE}/news`);
await cris.page.getByRole('heading', { name: /Versión \d/ }).first().waitFor();
await axe(cris.page, 'news (gl)');
// admin panel: summary in sentences, account search and disabling, invitations
{
  sql(`UPDATE users SET is_admin = 1 WHERE email = 'ana.${stamp}@example.com'`);
  await ana.page.goto(`${BASE}/admin`);
  // two-step verification is mandatory for the administration (#129): first the app, then the panel
  await ana.page.getByRole('heading', { name: 'Activa la verificación en dos pasos' }).waitFor();
  await axe(ana.page, 'admin: two-step verification needed');
  await ana.page.getByRole('link', { name: 'Ir a Seguridad' }).click();
  await ana.page.waitForURL(/\/settings#p-security$/);
  await ana.page.getByText('Como administras la app').waitFor();
  const tfa = ana.page.locator('#p-security');
  await tfa.getByLabel('Contraseña actual').last().fill('una frase bastante larga');
  await tfa.getByRole('button', { name: 'Empezar' }).click();
  await tfa.getByRole('img', { name: 'Código QR para la app de autenticación' }).waitFor();
  await axe(ana.page, 'settings: two-step verification, scan');
  const secret = (await tfa.locator('code.key').textContent()).replace(/\s/g, '');
  await tfa.getByLabel('Código de la app').fill('000000');
  await tfa.getByRole('button', { name: 'Activar' }).click();
  await tfa.getByText('Ese código no vale.').waitFor();
  await tfa.getByLabel('Código de la app').fill(totp(secret));
  await tfa.getByRole('button', { name: 'Activar' }).click();
  const codes = tfa.getByRole('list', { name: 'Códigos de recuperación' }).locator('code');
  await codes.first().waitFor();
  assert(await codes.count() === 10, 'ten recovery codes');
  const recovery = await codes.first().textContent();
  await axe(ana.page, 'settings: two-step verification, recovery codes');
  await tfa.getByRole('button', { name: 'Los he guardado' }).click();
  await tfa.getByText('Te quedan 10 códigos de recuperación').waitFor();
  // signing in now takes the code: from the app, or a recovery code once
  for (const [what, code] of [['app', totp(secret)], ['recovery', recovery]]) {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, locale: 'es-ES' });
    const page = await ctx.newPage();
    await page.goto(`${BASE}/login`);
    await page.getByLabel('Correo electrónico').fill(`ana.${stamp}@example.com`);
    await page.getByLabel('Contraseña').fill('una frase bastante larga');
    await page.getByRole('button', { name: 'Entrar' }).click();
    const field = page.getByLabel('Código de la app');
    await field.waitFor();
    assert(await field.evaluate((el) => el === document.activeElement), 'the code field gets the focus');
    if (what === 'app') {
      await field.fill('123456');
      await page.getByRole('button', { name: 'Entrar' }).click();
      await page.getByText('Ese código no vale.').waitFor();
      await axe(page, 'login: two-step code');
    }
    await field.fill(code);
    await page.getByRole('button', { name: 'Entrar' }).click();
    await page.waitForURL(new RegExp(`${BASE}/?$`));
    await ctx.close();
  }
  await ana.page.goto(`${BASE}/admin`);
  await ana.page.getByRole('heading', { name: 'Por hacer' }).waitFor();
  await axe(ana.page, 'admin summary');
  await ana.page.getByRole('tab', { name: /^Buzón/ }).click();
  await ana.page.getByRole('button', { name: /^Contestados/ }).click();
  await ana.page.getByText('Lo apuntamos').waitFor();
  await axe(ana.page, 'admin mailbox');
  await ana.page.getByRole('tab', { name: 'Usuarias' }).click();
  await ana.page.getByLabel('Buscar por nombre, @nick o correo').fill(`cris.${stamp}`);
  await ana.page.getByRole('button', { name: 'Buscar' }).click();
  const row = ana.page.locator('[data-user-row]');
  await row.nth(1).waitFor({ state: 'detached' }); // only the search hit is left
  // on a phone the row opens a sheet with the account and what can be done with it
  await row.getByRole('button').click();
  const account = ana.page.getByRole('dialog');
  await account.getByText(`cris.${stamp}@example.com`).waitFor();
  await account.getByRole('button', { name: 'Desactivar' }).click();
  await ana.page.getByRole('alertdialog').getByRole('button', { name: 'Desactivar' }).click();
  await account.getByText('Desactivada').waitFor();
  await axe(ana.page, 'admin account');
  await account.getByRole('button', { name: 'Cerrar' }).click();
  await account.waitFor({ state: 'detached' });
  await row.getByText('Desactivada').waitFor();
  await axe(ana.page, 'admin users');
  // on a wide screen everything is in the table
  const phoneSize = ana.page.viewportSize();
  await ana.page.setViewportSize({ width: 1280, height: 900 });
  await ana.page.getByRole('row').filter({ hasText: `cris.${stamp}@` }).getByRole('button', { name: 'Reactivar' }).click();
  await row.getByRole('button', { name: 'Desactivar' }).waitFor();
  await axe(ana.page, 'admin users, table');
  await ana.page.setViewportSize(phoneSize);
  await ana.page.getByRole('tab', { name: 'Invitaciones' }).click();
  await ana.page.getByRole('button', { name: /invitación/i }).click();
  await ana.page.getByLabel('Enlace de invitación').first().waitFor();
  await axe(ana.page, 'admin invitations');
  // every game, whoever plays it (#116): the list with its filters, and one as a spectator without the chat
  await ana.page.getByRole('tab', { name: 'Partidas' }).click();
  const gameRow = ana.page.locator('[data-game-row]').getByRole('button', { expanded: false }).first();
  await gameRow.waitFor();
  await axe(ana.page, 'admin games');
  await ana.page.getByRole('button', { name: /^Salas/ }).click();
  await ana.page.getByRole('button', { name: /^En curso/ }).click();
  await ana.page.locator('[data-game-row="active"]').first().waitFor(); // the running games are back
  // a row unfolds the game at a glance, and from there you go in; the arrow comes back to the same list
  await gameRow.click();
  await ana.page.getByText('Patrimonio').first().waitFor();
  await axe(ana.page, 'admin game at a glance');
  const watch = ana.page.locator('[data-game-row]').getByRole('link', { name: /^Mirar/ }).first();
  await watch.click();
  await ana.page.getByText('Estás mirando como administración. El chat no se muestra.').waitFor();
  await ana.page.locator('header a.back').click();
  await ana.page.waitForURL(/\/admin\?tab=games&filter=active/);
  await gameRow.click();
  await watch.click();
  await ana.page.getByText('Estás mirando como administración. El chat no se muestra.').waitFor();
  await ana.page.getByRole('tab', { name: /Historial/ }).waitFor();
  assert(await ana.page.getByRole('tab', { name: /Chat/ }).count() === 0, 'a spectator has no chat tab');
  assert(await ana.page.getByRole('tab', { name: /Tratos/ }).count() === 0, 'nor trades');
  assert(await ana.page.getByRole('button', { name: 'Pasar turno' }).count() === 1, 'the administration can pass the turn');
  await axe(ana.page, 'admin spectator');
  log('admin panel: two-step verification first (QR, recovery codes, sign in with a code), summary, disable/enable an account, invitations, every game as a spectator');

  // waiting list (#27): ask without an invitation, confirm with the e-mail link, the administration
  // lets you in and the second e-mail takes you to the registration
  sql('DELETE FROM rate_limit_hits');
  const MAIL = process.env.MAILPIT_URL ?? 'http://localhost:8025';
  const who = `uxia.${stamp}@example.com`;
  const mailLink = async (subject) => {
    for (let i = 0; i < 60; i++) {
      const q = encodeURIComponent(`to:"${who}" subject:"${subject}"`);
      const found = await (await fetch(`${MAIL}/api/v1/search?query=${q}`)).json();
      if (found.messages?.length) {
        const msg = await (await fetch(`${MAIL}/api/v1/message/${found.messages[0].ID}`)).json();
        return msg.Text.match(/https?:\/\/\S+/)[0];
      }
      await new Promise((r) => setTimeout(r, 500));
    }
    throw new Error(`no e-mail «${subject}» for ${who}`);
  };
  const newcomer = await browser.newContext({ ...devices['iPhone 13'], locale: 'es-ES' });
  const np = await newcomer.newPage();
  // the waiting list is for when the administration closes the registration (v3)
  await ana.page.goto(`${BASE}/admin?tab=requests`);
  await ana.page.getByRole('checkbox', { name: 'Registro abierto' }).uncheck();
  await ana.page.waitForFunction(() => fetch('/api/public/registration').then((r) => r.json()).then((r) => !r.open));
  await np.goto(`${BASE}/register`);
  await np.waitForURL(/\/join$/); // closed: it is the waiting list
  await np.goto(`${BASE}/login`);
  await np.getByRole('link', { name: 'Pide acceso' }).click();
  await np.waitForURL(/\/join$/);
  await np.getByLabel('Cómo quieres que te llamemos').waitFor();
  await axe(np, 'ask for access');
  await np.getByLabel('Correo electrónico').fill(who);
  await np.getByLabel('Cómo quieres que te llamemos').fill('Uxía');
  assert(await np.getByRole('button', { name: 'Pedir acceso' }).isDisabled(), 'no request without the 18+ and privacy boxes');
  for (const box of await np.getByRole('checkbox').all()) await box.check();
  await np.getByRole('button', { name: 'Pedir acceso' }).click();
  await np.getByRole('heading', { name: 'Mira tu correo' }).waitFor();
  await axe(np, 'ask for access: sent');
  await np.goto(await mailLink('Confirma tu correo'));
  await np.getByText('tu solicitud ya está en la lista').waitFor();
  await axe(np, 'ask for access: confirmed');
  await ana.page.goto(`${BASE}/admin?tab=requests`);
  const asking = ana.page.locator('li', { hasText: who });
  await asking.waitFor();
  await axe(ana.page, 'admin requests');
  await asking.getByRole('button', { name: 'Dar paso' }).click();
  await ana.page.getByRole('alertdialog').getByRole('button', { name: 'Dar paso' }).click();
  await ana.page.getByRole('heading', { name: 'Decididas' }).waitFor();
  await ana.page.locator('li', { hasText: who }).getByText('Con paso').waitFor();
  await np.goto(await mailLink('Ya puedes entrar'));
  await np.getByLabel('Nombre visible').fill('Uxía');
  await np.getByLabel('Correo electrónico').fill(who);
  await np.getByLabel('Contraseña').fill('una frase bastante larga');
  await np.getByRole('checkbox', { name: /He leído y acepto/ }).check();
  assert(await np.getByRole('button', { name: 'Crear cuenta' }).isDisabled(), 'no account without the 18+ box');
  await np.getByRole('checkbox', { name: 'Tengo 18 años o más.' }).check();
  await np.getByRole('button', { name: 'Crear cuenta' }).click();
  await np.waitForURL(/\/welcome/);
  await ana.page.reload();
  await ana.page.locator('li', { hasText: who }).getByText('Ya tiene cuenta').waitFor();
  await ana.page.getByRole('checkbox', { name: 'Registro abierto' }).check();
  await ana.page.waitForFunction(() => fetch('/api/public/registration').then((r) => r.json()).then((r) => r.open));
  await newcomer.close();
  log('waiting list: ask for access (18+), confirm by e-mail, the administration lets her in, she registers with the link');
}
// ---------------------------------------------------------------- open registration and confirming the address (v3)
{
  const MAIL = process.env.MAILPIT_URL ?? 'http://localhost:8025';
  const ctx = await browser.newContext({ ...devices['iPhone 13'], locale: 'es-ES' }), p = await ctx.newPage();
  const typo = `noa.mal.${stamp}@example.com`, right = `noa.${stamp}@example.com`;
  await p.goto(`${BASE}/login`);
  await p.getByRole('link', { name: 'Crear cuenta' }).click();
  await p.getByLabel('Nombre visible').fill('Noa');
  await p.getByLabel('Correo electrónico').fill(`ana.${stamp}@example.com`); // somebody has it already
  await p.getByLabel('Contraseña').fill('una frase bastante larga');
  for (const box of await p.getByRole('checkbox').all()) await box.check();
  await axe(p, 'create account');
  await p.getByRole('button', { name: 'Crear cuenta' }).click();
  await p.getByText('Ese correo ya tiene cuenta.').waitFor();
  assert(await p.getByLabel('Correo electrónico').evaluate((el) => el === document.activeElement && el.getAttribute('aria-invalid') === 'true'), 'the error is next to its field, and the cursor in it');
  await axe(p, 'create account: a field with its error');
  await p.getByLabel('Correo electrónico').fill(typo);
  await p.getByRole('button', { name: 'Crear cuenta' }).click();
  await p.waitForURL(/\/welcome/);
  await p.goto(`${BASE}/`);
  await p.getByRole('heading', { name: 'Confirma tu correo' }).waitFor(); // a notice, and the game goes on
  await p.getByRole('link', { name: 'Nueva partida' }).waitFor();
  await axe(p, 'home: address not confirmed yet');
  // three days later
  await p.evaluate(() => fetch('/api/test/confirm-days-over', { method: 'POST', headers: { 'X-Requested-With': 'ptaspoly' } }));
  await p.goto(`${BASE}/games`);
  await p.getByRole('button', { name: 'Ya lo he confirmado' }).click();
  await p.getByText('Aún no está confirmado.').waitFor();
  await axe(p, 'confirm your address');
  await p.getByRole('button', { name: 'Cambiar el correo' }).click();
  await p.getByLabel('Correo nuevo').fill(right);
  await p.getByLabel('Contraseña actual').fill('no es esta');
  await p.getByRole('button', { name: 'Guardar y enviar el enlace' }).click();
  await p.getByText('La contraseña actual no es correcta.').waitFor();
  await p.getByLabel('Contraseña actual').fill('una frase bastante larga');
  await p.getByRole('button', { name: 'Guardar y enviar el enlace' }).click();
  await p.getByText(`Enlace enviado a ${right}`).waitFor();
  let link = null;
  for (let i = 0; i < 60 && !link; i++) {
    const found = await (await fetch(`${MAIL}/api/v1/search?query=${encodeURIComponent(`to:"${right}"`)}`)).json();
    if (found.messages?.length) link = (await (await fetch(`${MAIL}/api/v1/message/${found.messages[0].ID}`)).json()).Text.match(/https?:\/\/\S+/)[0];
    else await p.waitForTimeout(500);
  }
  assert(link, 'the link arrives at the corrected address');
  // opened on another device; here «Ya lo he confirmado» is enough
  const other = await (await browser.newContext({ locale: 'es-ES' })).newPage();
  await other.goto(link);
  await other.getByText('¡Correo confirmado!').waitFor();
  await other.context().close();
  // coming back to the app notices it too: the button may be gone already
  await p.getByRole('button', { name: 'Ya lo he confirmado' }).click({ timeout: 3000 }).catch(() => {});
  await p.getByRole('link', { name: 'Nueva partida' }).first().waitFor();
  assert(await p.getByRole('heading', { name: 'Confirma tu correo' }).count() === 0, 'back to the games');
  await ctx.close();
  log('open registration: an account without a code, the error next to its field, and after three days the address has to be confirmed');
}
// ---------------------------------------------------------------- errors next to their field (v3)
{
  const ctx = await browser.newContext({ ...devices['iPhone 13'], locale: 'es-ES' }), p = await ctx.newPage();
  /** the message hangs from the field, that is marked and has the cursor */
  const under = async (field, text) => {
    await p.getByText(text).waitFor();
    assert(await field.evaluate((el, text) => el === document.activeElement && el.getAttribute('aria-invalid') === 'true'
      && el.getAttribute('aria-describedby').split(' ').some((id) => document.getElementById(id)?.textContent.includes(text)), text), `«${text}» is under its field`);
  };
  await p.goto(`${BASE}/login`);
  await p.getByLabel('Correo electrónico').fill(`ana.${stamp}@example.com`);
  await p.getByLabel('Contraseña').fill('esta no es');
  await p.getByRole('button', { name: 'Entrar' }).click();
  await under(p.getByLabel('Contraseña'), 'Correo o contraseña incorrectos.');
  await axe(p, 'login: wrong password');
  await ctx.close();
  const eva = await newPlayer('Eva');
  const q = eva.page, card = (name) => q.locator('form', { has: q.getByRole('heading', { name, exact: true }) });
  await q.goto(`${BASE}/settings#p-security`);
  const pass = card('Contraseña');
  await pass.getByLabel('Contraseña actual').fill('esta no es');
  await pass.getByLabel('Contraseña nueva').fill('otra frase bastante larga');
  await pass.getByRole('button', { name: 'Cambiar contraseña' }).click();
  await pass.getByText('La contraseña actual no es correcta.').waitFor();
  assert(await pass.getByLabel('Contraseña actual').evaluate((el) => el === document.activeElement), 'back in the field that is wrong');
  await axe(q, 'settings: security, a field with its error');
  const mail = card('Correo');
  await mail.getByLabel('Correo nuevo').fill(`ana.${stamp}@example.com`);
  await mail.getByLabel('Contraseña actual').fill('una frase bastante larga');
  await mail.locator('button:not([type=button])').click();
  await mail.getByText('Ese correo ya tiene cuenta.').waitFor();
  await q.context().close();
  log('errors next to their field: signing in, password and address in Settings');
}
// ---------------------------------------------------------------- friends (#26)
{
  // Bea (desktop: two columns) gives Ana (phone: tabs) her code; the link opens «Añadir» with Bea already looked up
  await bea.page.goto(`${BASE}/friends`);
  await bea.page.getByRole('heading', { name: 'Tu código de amistad' }).waitFor();
  const beaCode = (await bea.page.locator('#code-card .code').innerText()).replace(/\s/g, '');
  assert(/^[A-Z0-9]{8}$/.test(beaCode), `a friend code (${beaCode})`);
  await axe(bea.page, 'friends (desktop)');
  await ana.page.goto(`${BASE}/friends?code=${beaCode}`);
  const anaAdd = ana.page.getByRole('tabpanel', { name: 'Añadir' });
  await anaAdd.getByText('Bea', { exact: true }).waitFor();
  await axe(ana.page, 'friends: add (phone)');
  await anaAdd.getByRole('button', { name: 'Enviar solicitud' }).click();
  await anaAdd.getByText('Solicitud enviada', { exact: true }).waitFor();
  // nobody is listed: only the exact @nick or code finds one person
  await anaAdd.getByLabel('@nick o código de amistad').fill('@nadie-se-llama-asi');
  await anaAdd.getByText('No hay nadie con ese @nick o código.').waitFor();
  await ana.page.getByRole('tab', { name: 'Solicitudes' }).click();
  await ana.page.getByRole('tabpanel', { name: 'Solicitudes' }).getByText('Esperando respuesta').waitFor();
  await axe(ana.page, 'friends: requests (phone)');
  // Bea sees the number on «Amigas», in the bar, and accepts
  await bea.page.goto(`${BASE}/`);
  const beaFriends = bea.page.getByRole('navigation', { name: 'Secciones' }).getByRole('link', { name: /^Amigas\s*, .*1 sin responder$/ });
  await beaFriends.waitFor({ timeout: 70000 }); // the watcher refreshes /me now and then
  await beaFriends.click();
  await bea.page.getByRole('button', { name: 'Aceptar a Ana' }).click();
  await bea.page.getByRole('heading', { name: /Tus amistades/ }).waitFor();
  await bea.page.locator('.people').getByText('Ana', { exact: true }).first().waitFor();
  log('friends: Ana adds Bea by her code link, Bea sees the request in the bar and accepts');
  // a friend's profile: from the list, you against them, without what she hides; and the challenge
  await ana.page.goto(`${BASE}/`); // from the list itself only the #part would change, and it would stay as it was
  await ana.page.goto(`${BASE}/friends#amistades`);
  await ana.page.getByRole('link', { name: /^Bea/ }).click();
  await ana.page.getByRole('heading', { level: 1, name: 'Bea' }).waitFor();
  await ana.page.getByText('«Compro primero y pregunto después.»').waitFor();
  await ana.page.getByRole('row', { name: /subastas ganadas/ }).waitFor();
  await ana.page.getByRole('heading', { name: 'Sus números' }).waitFor();
  assert(await ana.page.getByRole('heading', { name: 'Últimas partidas' }).count() === 0, 'what she hides is not there');
  await axe(ana.page, "a friend's profile (phone)");
  await ana.page.getByRole('button', { name: 'Más opciones: Bea' }).click();
  await ana.page.getByRole('button', { name: 'Bloquear', exact: true }).waitFor();
  await axe(ana.page, "a friend's profile: menu (phone)");
  await ana.page.keyboard.press('Escape');
  await ana.page.getByRole('link', { name: 'Retar a una partida' }).click();
  await ana.page.waitForURL(/\/games\/new\?friend=\d+$/);
  await ana.page.waitForFunction(() => document.querySelector('input[type=checkbox]:checked[value]'));
  assert(await ana.page.getByRole('group', { name: /^Invitar \(/ }).getByRole('checkbox', { name: /Bea/ }).isChecked(), 'the challenge starts with Bea invited');
  await ana.page.goto(`${BASE}/friends/999999`);
  await ana.page.getByText('Aquí no hay nadie. Solo puedes ver el perfil de tus amistades.').waitFor();
  log("friends: Bea's profile, and a game with her in one tap");
  // Ana starts a room with Bea in it straight away
  await ana.page.goto(`${BASE}/games/new`);
  await ana.page.getByLabel('Nombre de la partida').fill('Os xoves');
  const seat = ana.page.getByRole('group', { name: /^Invitar \(/ }).getByRole('checkbox', { name: /Bea/ });
  await seat.check();
  // and bots with the free seats left: Ana, Bea and up to four bots (#336)
  const moreBots = ana.page.getByRole('button', { name: 'Añadir un bot' }), lessBots = ana.page.getByRole('button', { name: 'Quitar un bot' });
  assert(await lessBots.isDisabled(), 'no bots to begin with');
  for (let k = 0; k < 4; k++) await moreBots.click();
  assert(await moreBots.isDisabled(), 'no more bots than free seats');
  for (let k = 0; k < 3; k++) await lessBots.click();
  await ana.page.getByText('invitas a Bea · con 1 bot').locator('visible=true').first().waitFor(); // a list or one line, by width
  await axe(ana.page, 'new game with friends');
  await ana.page.getByRole('button', { name: 'Crear partida' }).click();
  await ana.page.getByRole('button', { name: 'Invitar amistades' }).click();
  assert(await ana.page.locator('.players li:not(.free)').count() === 3, 'the bot is already sitting in the room');
  const sheet = ana.page.getByRole('dialog', { name: 'Invitar amistades' });
  await sheet.getByText('ya está en la sala').waitFor();
  await ana.page.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running' || a.effect?.getComputedTiming().iterations === Infinity));
  assert(await sheet.getByRole('checkbox', { name: /Bea/ }).isDisabled(), 'whoever is in the room cannot be invited again');
  await axe(ana.page, 'lobby: invite friends');
  await sheet.getByRole('button', { name: 'Cerrar' }).click();
  await ana.page.locator('.players').getByText('Bea').waitFor();
  log('friends: a room created with a friend seats her; the invite sheet shows her as already in');
  // blocking is silent: Cris played with Bea, Bea adds him from «Gente con la que ya jugaste», he blocks her
  await bea.page.goto(`${BASE}/friends`);
  await bea.page.getByRole('button', { name: 'Añadir a Cris' }).click();
  await bea.page.getByText('Esperando respuesta').waitFor();
  // the admin panel switched his account off and on, which ended his sessions: sign in again
  await cris.page.goto(`${BASE}/login`);
  if (!(await cris.page.evaluate(async () => (await fetch('/api/me', { credentials: 'include' })).ok))) {
    await cris.page.getByLabel('Correo electrónico').fill(`cris.${stamp}@example.com`);
    await cris.page.getByLabel(/Contraseña|Contrasinal/).fill('una frase bastante larga');
    await cris.page.getByRole('button', { name: 'Entrar' }).click();
    await cris.page.waitForURL((u) => !u.pathname.startsWith('/login'));
  }
  await cris.page.goto(`${BASE}/friends#solicitudes`);
  const crisCode = (await cris.page.locator('#code-card .code').innerText().catch(() => '')).replace(/\s/g, '');
  await cris.page.getByRole('tab', { name: /^Solicitudes/, selected: true }).waitFor();
  await cris.page.getByRole('button', { name: /^(Más opciones|Máis opcións): Bea/ }).click(); // Cris reads the app in Galician by now
  await cris.page.getByRole('button', { name: 'Bloquear', exact: true }).click();
  await cris.page.getByRole('alertdialog').getByRole('button', { name: 'Bloquear', exact: true }).click();
  await cris.page.getByRole('tab', { name: /^(Amistades|Amizades)$/ }).click();
  await cris.page.getByRole('heading', { name: /Bloqueadas/ }).waitFor();
  await axe(cris.page, 'friends: blocked (phone)');
  await cris.page.goto(`${BASE}/friends#anadir`); // only the #part changes, no reload: the tab follows it anyway
  await cris.page.getByRole('tab', { name: /^(Añadir|Engadir)$/, selected: true }).waitFor();
  const code = crisCode || (await cris.page.evaluate(async () => (await (await fetch('/api/friends', { credentials: 'include' })).json()).code));
  await bea.page.goto(`${BASE}/friends`);
  await bea.page.getByLabel('@nick o código de amistad').fill(code);
  await bea.page.getByText('No hay nadie con ese @nick o código.').waitFor();
  log('friends: blocking is silent (for Bea, Cris does not exist)');
}
// the installed app (#56): manifest with icons, shortcuts and screenshots, and iPhone launch screens, all served
{
  const visitor = await (await browser.newContext()).newPage();
  const res = await visitor.goto(`${BASE}/manifest.webmanifest`);
  const manifest = await res.json();
  const files = [...manifest.icons, ...manifest.shortcuts.flatMap((s) => s.icons), ...manifest.screenshots].map((f) => f.src);
  if (manifest.shortcuts.length < 2 || !manifest.screenshots.some((s) => s.form_factor === 'narrow') || !manifest.screenshots.some((s) => s.form_factor === 'wide')) {
    throw new Error('the manifest needs its shortcuts and a narrow and a wide screenshot');
  }
  await visitor.goto(`${BASE}/login`);
  const splash = await visitor.locator('link[rel="apple-touch-startup-image"]').evaluateAll((ls) => ls.map((l) => new URL(l.href).pathname));
  if (splash.length < 10) throw new Error(`only ${splash.length} iPhone/iPad launch screens`);
  for (const src of [...files, ...splash]) {
    const r = await visitor.request.get(new URL(src, BASE).href);
    if (!r.ok()) throw new Error(`${src} -> ${r.status()}`);
  }
  await visitor.context().close();
  log(`installed app: manifest, ${manifest.shortcuts.length} shortcuts, ${manifest.screenshots.length} screenshots and ${splash.length} launch screens`);
}
// the page strangers land on (v3): the front page, with the ways in, and nothing for adults
{
  const visitor = await (await browser.newContext({ viewport: { width: 1280, height: 900 }, locale: 'es-ES' })).newPage();
  await visitor.goto(`${BASE}/`);
  await visitor.waitForURL(/\/hello$/);
  await visitor.getByRole('heading', { name: 'Compra calles, construye casiñas y arruina a tu gente' }).waitFor();
  await visitor.getByRole('heading', { name: 'Campus USC (Santiago)' }).waitFor();
  assert(!/boyberry/i.test((await visitor.content()).replace(/<style[^]*?<\/style>/g, '')), 'the boards for adults are not on the front page');
  assert(await visitor.getByRole('link', { name: 'Crear cuenta' }).count() === 2, 'the way in, at the top and at the end');
  await axe(visitor, 'front page');
  await visitor.screenshot({ path: `${SHOTS}/portada.png`, fullPage: true });
  await visitor.getByRole('link', { name: 'Tengo un código de invitación' }).first().click();
  await visitor.waitForFunction(() => document.activeElement?.getAttribute('placeholder') === 'Código');
  await axe(visitor, 'login');
  // a link to somewhere inside keeps its place through the sign-in
  await visitor.goto(`${BASE}/games/public`);
  await visitor.waitForURL((u) => u.pathname.endsWith('/login') && u.searchParams.get('next')?.endsWith('/games/public'));
  // the card of a shared link has its picture
  const card = await visitor.locator('meta[property="og:image"]').getAttribute('content');
  assert((await visitor.request.get(new URL(new URL(card).pathname, BASE).href)).ok(), 'the picture of a shared link is served');
  // legal texts on a phone: every table column fits, nothing hidden to the right
  const phone = await (await browser.newContext({ ...devices['iPhone 13'], locale: 'es-ES' })).newPage();
  for (const doc of ['privacy', 'cookies']) {
    await phone.goto(`${BASE}/${doc}`);
    await phone.locator('table').first().waitFor();
    const hidden = await phone.evaluate(() => [...document.querySelectorAll('table')].map((t) => t.scrollWidth - t.clientWidth).filter((d) => d > 1));
    assert(hidden.length === 0, `${doc}: tables fit a phone (${hidden})`);
  }
  log('legal texts: tables fit a phone');
}
} // part «app»

await browser.close();
if (process.env.AXE_LIST) console.log([...axeChecked].map((x) => `axe> ${x}`).join('\n'));
if (axeFailures.length) {
  console.error(`\nAccessibility (axe, WCAG 2.2 AA): ${axeFailures.length} problems\n  - ${axeFailures.join('\n  - ')}`);
  process.exit(1);
}
console.log(`✓ axe: no WCAG 2.2 A/AA problems in ${axeChecked.size} screens`);
console.log('ALL GOOD');
