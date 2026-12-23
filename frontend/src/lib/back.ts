/*
 * Where «Volver» goes from each screen (#299): always the same place, also when you came from a
 * notice or a link. The browser's own back button keeps doing its thing. Home, the sections of the
 * bar at the top (Partidas, Amigas, Tableros) and a game's own header need none.
 */
export type BackTo = { path: string; label: 'nav.home' | 'nav.games' | 'auth.login' };

export function backFrom(path: string, signedIn: boolean): BackTo {
  if (!signedIn) return { path: '/login', label: 'auth.login' };
  if (path.startsWith('/games')) return { path: '/games', label: 'nav.games' };
  return { path: '/', label: 'nav.home' };
}
