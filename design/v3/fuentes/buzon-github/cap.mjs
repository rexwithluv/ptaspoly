// node cap.mjs <base local> <sesión guardada.json> <carpeta>: el buzón con estados, el aviso y el borrador (la API va simulada)
import { createRequire } from 'node:module';
const R = new URL('../../../../', import.meta.url).pathname, { chromium } = createRequire(R + 'e2e/')('playwright'), [B, STATE, OUT] = process.argv.slice(2), b = await chromium.launch();
const m = (id, kind, text, at, more = {}) => ({ id, kind, text, at, reply: null, replied_at: null, unread: false, progress: 'received', done_in: null, ...more });
const nuevos = [
  m(14, 'idea', 'Estaría bien poder elegir cuántas casiñas hacen falta para la iglesia.', '2026-12-26T18:20:00'),
  m(13, 'complaint', 'Me llegan demasiados avisos cuando hay varias subastas a la vez.', '2026-12-26T18:12:00'),
  m(12, 'bug', 'Al girar el móvil en mitad de una subasta, el botón de pujar queda debajo del teclado.', '2026-12-26T18:05:00'),
  m(11, 'praise', 'La música del BoyBerry es una maravilla.', '2026-12-26T18:01:00')];
const estados = [
  m(9, 'bug', 'Al girar el móvil en mitad de una subasta, el botón de pujar queda debajo del teclado.', '2026-12-24T10:12:00', { progress: 'done', done_in: 'v3.2.0', unread: true }),
  m(8, 'idea', 'Estaría bien poder elegir cuántas casiñas hacen falta para la iglesia.', '2026-12-24T11:20:00', { progress: 'doing', reply: '¡Buena idea! Será una regla de la casa.', replied_at: '2026-12-24T17:05:00' }),
  m(7, 'complaint', 'Me llegan demasiados avisos cuando hay varias subastas a la vez.', '2026-12-23T13:02:00'),
  m(6, 'praise', 'La música del BoyBerry es una maravilla.', '2026-12-22T22:41:00', { progress: 'read' })];
const P = (id, name, username) => ({ id, name, username }), row = (id, kind, text, at, from, more) => ({ id, kind, text, status: 'open', at, app_version: '3.1.0', from, reply: null, replied_at: null, replied_by: null, ...more }), issue = (n) => ({ number: n, url: 'https://example.com/' + n });
const box = { counts: { open: 3, answered: 8, archived: 5 }, more: false, messages: [
  row(12, 'bug', 'Al girar el móvil en mitad de una subasta, el botón de pujar queda debajo del teclado.', '2026-12-26T09:12:00', P(4, 'Bea', 'bea'), { issue: issue(12), progress: 'doing', draft: 'Gracias por avisar. Lo hemos comprobado y falla: la barra de pujar no se recoloca al girar el móvil. Estamos arreglándolo.' }),
  row(14, 'idea', 'Estaría bien poder elegir cuántas casiñas hacen falta para la iglesia.', '2026-12-26T11:20:00', P(5, 'Iria', 'iria'), { issue: issue(14), draft: '¡Buena idea! La apuntamos como posible regla de la casa.' }),
  row(15, 'complaint', 'Me llegan demasiados avisos cuando hay varias subastas a la vez.', '2026-12-26T18:12:00', P(6, 'Dani', 'dani'), { issue: issue(15) })] };
async function shot(name, path, width, height, admin, mine, act, from) {
  const c = await b.newContext({ storageState: STATE, viewport: { width, height }, deviceScaleFactor: 2, locale: 'es-ES', timezoneId: 'Europe/Madrid', reducedMotion: 'reduce', colorScheme: 'light' }), p = await c.newPage();
  p.on('pageerror', (e) => console.error(name, e.message));
  const json = (r, body) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(body) });
  await p.route('**/api/**', async (r) => { const u = new URL(r.request().url()).pathname.replace('/api', '');
    if (u === '/me') { const a = await r.fetch(); return json(r, { ...(await a.json()), feedback_replies: 0, news: [], to_claim: 0, legal_pending: [], is_admin: admin, two_factor_required: false }); }
    if (u === '/feedback') return json(r, { messages: mine, shared: true }); if (u === '/feedback/read') return json(r, {});
    if (u === '/admin/feedback') return json(r, box); if (u === '/admin/invitations') return json(r, []); return r.continue(); });
  await p.goto(B + path); await p.locator('h1').first().waitFor(); await p.waitForTimeout(1500); await p.evaluate(() => { document.querySelectorAll('.push-notice, .install').forEach((e) => e.remove()); document.querySelector('.topbar, body header, nav')?.style.setProperty('position', 'static'); });
  await act?.(p); await p.evaluate(() => { document.activeElement?.blur(); scrollTo(0, 0); }); await p.waitForTimeout(300);
  await (from ? p.locator(from) : p).screenshot({ path: `${OUT}/${name}.png`, ...(from ? {} : { fullPage: true }) }); await c.close();
}
async function aviso() { // cómo llega al móvil
  const p = await b.newPage({ viewport: { width: 390, height: 200 }, deviceScaleFactor: 2 });
  await p.setContent(`<style>body{margin:0;padding:18px 14px;background:#8a8f99;font:15px/1.35 system-ui,sans-serif;color:#111}div{background:#f4f4f6;border-radius:16px;padding:12px 14px;display:grid;gap:2px}small{color:#555;display:flex;justify-content:space-between}</style><div><small><span>PtasPoly</span><span>ahora</span></small><b>Ya está hecho</b><span>Lo que contaste en el buzón está en la versión 3.2.0. Gracias por contarlo.</span></div>`);
  await p.screenshot({ path: `${OUT}/aviso.png`, fullPage: false, clip: { x: 0, y: 0, width: 390, height: 128 } }); await p.close();
}
await Promise.all([aviso(),
  shot('recibido', '/feedback', 390, 844, false, nuevos, null, '[aria-labelledby=feedback-sent]'), shot('estados', '/feedback', 390, 844, false, estados, null, '[aria-labelledby=feedback-sent]'),
  shot('caja', '/feedback', 390, 844, false, [], null, 'form.card'), shot('pc', '/feedback', 1160, 700, false, estados),
  shot('admin', '/admin?tab=feedback', 860, 700, true, [], async (p) => { await p.getByRole('button', { name: 'Revisar y contestar' }).nth(1).click(); }, '[aria-labelledby=fb-title]')]);
await b.close();
