// The picture of a shared link (og:image, 1200x630): the top of the front page, without its buttons.
//   BASE_URL=http://localhost:8080 node e2e/make-share-image.mjs
import { chromium } from 'playwright';

const BASE = process.env.BASE_URL ?? 'http://localhost:8080';
const OUT = new URL('../frontend/static/screens/share.jpg', import.meta.url).pathname;
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, locale: 'es-ES', reducedMotion: 'reduce', colorScheme: 'light' });
await page.goto(`${BASE}/hello`);
await page.locator('.show .board').waitFor();
await page.addStyleTag({ content: `
  header, footer, .front > :not(.hero), .hero .say > :not(h1, p) { display: none !important; }
  main { padding: 0 !important; } .front { padding: 0 !important; max-width: none !important; }
  .hero { height: 630px; padding: 0 45px 0 60px; box-sizing: border-box; grid-template-columns: 1fr 550px !important; }
  .hero h1 { font-size: 58px !important; } .hero .say { font-size: 24px !important; gap: 22px !important; }` });
await page.evaluate(() => document.fonts.ready);
await page.waitForTimeout(600);
await page.screenshot({ path: OUT, type: 'jpeg', quality: 85 });
console.log('✓ share.jpg');
await browser.close();
