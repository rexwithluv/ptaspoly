/**
 * What the search engines see. Only these pages may appear in one: any other (a game, an invitation,
 * a profile, a link to change the password, a page that does not exist) says «noindex» by itself
 * (routes/+layout.svelte), so a new screen is never published by mistake.
 */
export const PUBLIC_PAGES = {
  '/': 'site.home',
  '/register': 'site.register',
  '/login': 'site.login',
  '/help': 'site.help',
  '/news': 'site.news',
  '/terms': 'site.terms',
  '/privacy': 'site.privacy',
  '/cookies': 'site.cookies'
} as const;

export type PublicPage = keyof typeof PUBLIC_PAGES;

/** The public page of an address (without the base path), or null: that one stays out of the search engines. */
export function publicPage(path: string): PublicPage | null {
  // «/» takes whoever has no session to the front page: the same one, for a search engine
  const clean = path === '/hello' ? '/' : path.replace(/(.)\/$/, '$1') || '/';
  return Object.hasOwn(PUBLIC_PAGES, clean) ? (clean as PublicPage) : null;
}

export function sitemap(root: string): string {
  const urls = Object.keys(PUBLIC_PAGES).map((p) => `  <url><loc>${root}${p}</loc></url>`);
  return `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls.join('\n')}\n</urlset>\n`;
}

/**
 * Nothing is closed to the robots here on purpose: a page has to be read to find its «noindex», the texts of the
 * help and the legal pages come from /api, and WhatsApp needs an invitation's page to show its card.
 */
export const robots = (root: string) => `User-agent: *\nAllow: /\n\nSitemap: ${root}/sitemap.xml\n`;
