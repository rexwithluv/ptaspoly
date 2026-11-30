import { base } from '$app/paths';
import { APP_NAME } from '$lib/brand';

// Generated at build time so the app name lives in one place (PUBLIC_APP_NAME).
export const prerender = true;

export function GET() {
  const manifest = {
    name: APP_NAME,
    short_name: APP_NAME,
    description: 'Compra, vende y construye casiñas con tu gente, por turnos y sin prisas.',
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
    ],
    // long-press menu of the installed app's icon (Android, Windows, macOS)
    shortcuts: [
      { name: 'Mis partidas', short_name: 'Partidas', url: `${base}/games`, icons: [{ src: `${base}/icons/shortcut-games.png`, sizes: '96x96', type: 'image/png' }] },
      { name: 'Nueva partida', short_name: 'Nueva', url: `${base}/games/new`, icons: [{ src: `${base}/icons/shortcut-new.png`, sizes: '96x96', type: 'image/png' }] }
    ],
    // shown by Android and desktop Chrome in the install dialog (made by e2e/make-store-shots.mjs)
    screenshots: [
      { src: `${base}/screens/phone.jpg`, sizes: '780x1688', type: 'image/jpeg', form_factor: 'narrow', label: 'Tu turno en una partida, en el móvil' },
      { src: `${base}/screens/desktop.jpg`, sizes: '1280x800', type: 'image/jpeg', form_factor: 'wide', label: 'El tablero y tus partidas, en el ordenador' }
    ]
  };
  return new Response(JSON.stringify(manifest, null, 2), { headers: { 'content-type': 'application/manifest+json' } });
}
