// The screenshots of the install dialog (manifest "screenshots"): a game on a phone and on a
// desktop, in the default theme. Needs the stack with PTASPOLY_TEST_MODE=true. From the repo root:
//   node e2e/make-store-shots.mjs
import { execSync } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { chromium } from 'playwright';

const BASE = process.env.BASE_URL ?? 'http://localhost:8080';
const API = `${new URL(BASE).pathname.replace(/\/$/, '')}/api`;
const OUT = new URL('../frontend/static/screens/', import.meta.url);
mkdirSync(OUT, { recursive: true });
const sh = (cmd) => execSync(cmd, { encoding: 'utf8' });
const invite = () => sh('docker compose exec -T backend python -m ptaspoly_api.cli create-invite').match(/Code: (\S+)/)[1];
sh(`docker compose exec -T mariadb mariadb -uptaspoly -p"\${MARIADB_PASSWORD:-ptaspoly-dev-password}" ptaspoly -N -e "DELETE FROM rate_limit_hits"`);
const browser = await chromium.launch();
const stamp = Date.now();

async function register(name, context) {
  const page = await context.newPage();
  await page.goto(`${BASE}/invite/${invite()}`);
  await page.getByLabel('Nombre visible').fill(name);
  await page.getByLabel('Correo electrónico').fill(`store.${name.normalize("NFD").replace(/[^a-z]/gi, "").toLowerCase()}.${stamp}@example.com`);
  await page.getByLabel('Contraseña').fill('una frase bastante larga');
  await page.getByRole('radio', { name: /En femenino/ }).check();
  for (const box of await page.getByRole('checkbox').all()) await box.check(); // terms and 18+
  await page.getByRole('button', { name: 'Crear cuenta' }).click();
  await page.waitForURL(/\/welcome/);
  await page.getByRole('button', { name: /Ir a mis partidas|Seguir sin instalar/ }).click();
  return page;
}
const api = (page, method, path, body) => page.evaluate(async ([url, method, body]) => {
  const r = await fetch(url, { method, credentials: 'same-origin', headers: { 'X-Requested-With': 'ptaspoly', ...(body ? { 'Content-Type': 'application/json' } : {}) }, body: body ? JSON.stringify(body) : undefined });
  return r.json();
}, [`${API}${path}`, method, body ?? null]);

const phone = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, locale: 'es-ES', isMobile: true, hasTouch: true });
const desktop = await browser.newContext({ viewport: { width: 1280, height: 800 }, locale: 'es-ES' });
const uxia = await register('Uxía', phone);
const brais = await register('Brais', desktop);
const { id } = await api(uxia, 'POST', '/games', { name: 'Os domingos', board_id: 'default' });
await api(brais, 'POST', `/games/${id}/join`, {});
const game = await api(uxia, 'POST', `/games/${id}/start`);
const eid = Object.fromEntries(game.participants.map((p) => [p.name, p.engine_id]));
// a game in full swing: streets bought and built on both sides
await api(uxia, 'POST', `/test/games/${id}/state`, {
  players: { [eid['Uxía']]: { cash: 1240, position: 6 }, [eid['Brais']]: { cash: 980, position: 16 } },
  properties: { s01: { owner: eid['Uxía'], level: 2 }, s02: { owner: eid['Uxía'], level: 2 }, s06: { owner: eid['Uxía'] },
    s11: { owner: eid['Brais'], level: 1 }, s13: { owner: eid['Brais'] }, s14: { owner: eid['Brais'], level: 1 }, s05: { owner: eid['Brais'] } }
});
for (const [page, file] of [[uxia, 'phone.jpg'], [brais, 'desktop.jpg']]) {
  await page.goto(`${BASE}/games/${id}`);
  await page.getByRole('tab', { name: /Historial/ }).waitFor();
  await page.waitForTimeout(1500);
  for (const label of ['Vale', 'Entendido']) await page.getByRole('button', { name: label, exact: true }).click({ timeout: 800 }).catch(() => {});
  await page.waitForTimeout(500);
  await page.screenshot({ path: new URL(file, OUT).pathname, type: 'jpeg', quality: 82 });
  console.log('✓', file);
}
await browser.close();
