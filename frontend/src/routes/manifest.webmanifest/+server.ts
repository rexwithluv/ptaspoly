import { base } from '$app/paths';
import { APP_NAME } from '$lib/brand';

// Generated at build time so the app name lives in one place (PUBLIC_APP_NAME).
export const prerender = true;

export function GET() {
  const manifest = {
    name: APP_NAME,
    short_name: APP_NAME,
    description: 'Juego de casiñas por turnos entre amigas',
    id: `${base}/`,
    start_url: `${base}/`,
    scope: `${base}/`,
    display: 'standalone',
    orientation: 'portrait',
    background_color: '#cdb98f', // the default theme's page colour: no white flash on the splash screen
    theme_color: '#cdb98f',
    lang: 'es',
    icons: [
      { src: `${base}/icons/icon-192.png`, sizes: '192x192', type: 'image/png' },
      { src: `${base}/icons/icon-512.png`, sizes: '512x512', type: 'image/png' },
      { src: `${base}/icons/icon-512-maskable.png`, sizes: '512x512', type: 'image/png', purpose: 'maskable' },
      { src: `${base}/icons/icon.svg`, sizes: 'any', type: 'image/svg+xml' }
    ]
  };
  return new Response(JSON.stringify(manifest, null, 2), { headers: { 'content-type': 'application/manifest+json' } });
}
