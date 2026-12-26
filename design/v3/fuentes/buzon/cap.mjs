// node cap.mjs <base local> <sesión guardada.json> <carpeta>: las pantallas del buzón con mensajes de ejemplo (la API va simulada)
import { createRequire } from 'node:module';
const { chromium } = createRequire(new URL('../../../../e2e/', import.meta.url).pathname)('playwright'), [B, STATE, OUT] = process.argv.slice(2), b = await chromium.launch();
const mine = [
  { id: 3, kind: 'idea', text: 'Estaría bien poder elegir cuántas casiñas hacen falta para la iglesia.', at: '2026-12-25T11:20:00', reply: '¡Buena idea! La apuntamos para una de las próximas versiones.', replied_at: '2026-12-25T17:05:00', unread: true },
  { id: 2, kind: 'praise', text: 'La música del BoyBerry es una maravilla.', at: '2026-12-23T22:41:00', reply: null, replied_at: null, unread: false }];
const P = (id, name, username) => ({ id, name, username }), row = (id, kind, text, at, from) => ({ id, kind, text, status: 'open', at, app_version: '3.0.0', from, reply: null, replied_at: null, replied_by: null });
const box = { counts: { open: 3, answered: 8, archived: 5 }, more: false, messages: [
  row(9, 'bug', 'En el móvil, al girarlo en mitad de una subasta, el botón de pujar se queda debajo del teclado.', '2026-12-25T09:12:00', P(4, 'Bea', 'bea')),
  row(10, 'idea', 'Estaría bien poder elegir cuántas casiñas hacen falta para la iglesia.', '2026-12-25T11:20:00', P(5, 'Iria', 'iria')),
  row(11, 'complaint', 'Me llegan demasiados avisos cuando hay varias subastas a la vez.', '2026-12-25T13:02:00', P(6, 'Dani', 'dani'))] };
const overview = { version: '3.0.0', migration: null, users: { total: 24, verified: 22, active_7d: 15, new_7d: 3, disabled: 0 }, games: { lobby: 1, active: 6, finished: 31, abandoned: 2 },
  worker: { overdue_turns: 0, stuck_notifications: 0, last_notification_sent_at: '2026-12-25T17:01:00' }, last_24h: { failed_notifications: 0, failed_logins: 1 }, access_requests: { pending: 0 }, reports: { open: 1 }, feedback: { open: 3 }, stuck_games: { count: 0, first: null } };
async function shot(name, path, width, height, admin, act) {
  const c = await b.newContext({ storageState: STATE, viewport: { width, height }, deviceScaleFactor: 2, locale: 'es-ES', timezoneId: 'Europe/Madrid', reducedMotion: 'reduce', colorScheme: 'light' }), p = await c.newPage();
  p.on('pageerror', (e) => console.error(name, e.message));
  const json = (r, body) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(body) });
  await p.route('**/api/**', async (r) => { const u = new URL(r.request().url()).pathname.replace('/api', '');
    if (u === '/me') { const a = await r.fetch(); return json(r, { ...(await a.json()), feedback_replies: 1, news: [], to_claim: 0, legal_pending: [], is_admin: admin, two_factor_required: false }); }
    if (u === '/feedback') return json(r, { messages: mine }); if (u === '/feedback/read') return json(r, {});
    if (u === '/admin/feedback') return json(r, box); if (u === '/admin/overview') return json(r, overview); if (u === '/admin/invitations') return json(r, []); return r.continue(); });
  await p.goto(B + path); await p.locator('h1').first().waitFor(); await p.waitForTimeout(1500); await p.evaluate(() => document.querySelectorAll('.push-notice, .install').forEach((e) => e.remove()));
  await act?.(p); await p.evaluate(() => { document.activeElement?.blur(); scrollTo(0, 0); }); await p.waitForTimeout(300); await p.screenshot({ path: `${OUT}/${name}.png`, fullPage: name !== 'menu' }); await c.close();
}
const text = (p) => p.locator('textarea').first().fill('En el tablero de Tui-Vigo, ¿podríais poner las islas Cíes con su propio dibujo?');
await Promise.all([
  shot('movil', '/feedback', 390, 844, false, text), shot('menu', '/profile', 390, 560, false, async (p) => { await p.locator('button.who').click(); }), shot('pc', '/feedback', 1160, 700, false, text),
  shot('admin', '/admin?tab=feedback', 760, 700, true, async (p) => { await p.getByRole('button', { name: 'Contestar' }).nth(1).click(); await p.locator('textarea').fill('¡Buena idea! La apuntamos para una de las próximas versiones.'); }),
  shot('resumen', '/admin', 390, 844, true)]);
await b.close();
