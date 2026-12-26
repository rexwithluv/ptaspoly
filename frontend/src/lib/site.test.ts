import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { es } from './i18n/es';
import { gl } from './i18n/gl';
import { PUBLIC_PAGES, publicPage, robots, sitemap } from './site';

const ROUTES = 'src/routes';
const screens = (readdirSync(ROUTES, { recursive: true }) as string[]).filter((f) => f.endsWith('+page.svelte'));

describe('what the search engines see', () => {
  it('only public pages, and all of them exist', () => {
    for (const page of Object.keys(PUBLIC_PAGES)) expect(existsSync(`${ROUTES}${page}/+page.svelte`), page).toBe(true);
    const map = sitemap('https://example.org');
    expect(map.match(/<loc>[^<]+<\/loc>/g)).toHaveLength(Object.keys(PUBLIC_PAGES).length);
    expect(map).toContain('<loc>https://example.org/help</loc>');
    expect(robots('https://example.org')).toContain('Sitemap: https://example.org/sitemap.xml');
  });

  it('nothing private by mistake', () => {
    for (const p of ['/games', '/games/abc', '/invite/XYZ', '/reset', '/verify', '/profile', '/friends/3', '/admin', '/nope', '/helpful', '/constructor']) expect(publicPage(p), p).toBeNull();
    expect(publicPage('/hello')).toBe('/');
    expect(publicPage('')).toBe('/');
    expect(publicPage('/help/')).toBe('/help');
  });

  it('a description of its own, of the length a search engine shows, in both languages', () => {
    for (const texts of [es, gl] as Record<string, unknown>[]) {
      const said = Object.values(PUBLIC_PAGES).map((key) => String(texts[key]));
      expect(new Set(said).size).toBe(said.length);
      for (const s of said) expect(s.length, s).toBeGreaterThan(50), expect(s.length, s).toBeLessThanOrEqual(160);
    }
  });
});

describe('titles', () => {
  /** these get theirs from the component that draws them, or only send you to another page */
  const ELSEWHERE = ['LegalPage', 'NumbersPage'];
  it('every screen has one', () => {
    const without = screens.filter((f) => {
      const src = readFileSync(`${ROUTES}/${f}`, 'utf8');
      const drawsNothing = !src.replace(/<script[\s\S]*?<\/script>/g, '').trim();
      return !drawsNothing && !/<svelte:head>[\s\S]*<title>/.test(src) && !ELSEWHERE.some((c) => src.includes(`<${c}`));
    });
    expect(without).toEqual([]);
    for (const c of ELSEWHERE) expect(readFileSync(`src/lib/components/${c}.svelte`, 'utf8')).toContain('<title>');
  });
});
