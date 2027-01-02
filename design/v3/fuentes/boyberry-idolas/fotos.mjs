// Fotos de las ídolas del BoyBerry, con el entorno local en marcha (BASE_URL) y la página de prueba en frontend/src/routes/lab-idolas:
// node fotos.mjs <carpeta>
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)('playwright');
const out = process.argv[2], BASE = process.env.BASE_URL ?? 'http://localhost:5198';
const me = { id: 1, email: 'a@example.com', email_verified: true, verify_by: null, must_verify: false, display_name: 'Ana', piece: 'octopus', avatar_color: '#0072b2', locale: 'es', is_admin: false, legal_pending: [], news: [], friend_requests: 0, to_claim: 0,
  feedback_replies: 0, push_available: false, email_available: true, ui_prefs: { theme: 'tradicional', dark: 'light', festive: false, motion: 'off' }, timezone: 'Europe/Madrid', quiet_start: null, quiet_end: null, away_until: null, address: 'f', pronouns: 'ella', motto: null, cover: 'vila',
  profile_hidden: [], frame: null, title: null, username: 'ana', username_suggestion: null, two_factor: false, two_factor_available: false, two_factor_required: false };
const b = await chromium.launch();
const ctx = await b.newContext({ viewport: { width: 1560, height: 900 }, deviceScaleFactor: 2, locale: 'es-ES', reducedMotion: 'reduce' });
await Promise.all('icons first room wait mia badgyal ariana'.split(' ').map(async (v) => {
  const p = await ctx.newPage();
  await p.route((u) => u.pathname.startsWith('/api/'), (r) => r.fulfill({ json: new URL(r.request().url()).pathname.endsWith('/me') ? me : r.request().url().includes('games') ? [] : {} }));
  await p.goto(`${BASE}/lab-idolas?v=${v}`); await p.locator('#lab').waitFor(); await p.evaluate(() => document.fonts.ready.then(() => 0)); await p.waitForTimeout(500);
  await p.locator('#lab').screenshot({ path: `${out}/${v}.png` });
}));
await b.close();
