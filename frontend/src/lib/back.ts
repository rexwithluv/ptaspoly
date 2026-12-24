/*
 * Where «Volver» goes from each screen (#299): always the same place, also when you came from a
 * notice or a link. The browser's own back button keeps doing its thing. Home, the sections of the
 * bar at the top (Partidas, Amigas) and a game's own header need none.
 */
export type BackTo = { path: string; label: 'nav.home' | 'nav.games' | 'auth.login' | 'new.title' | 'nav.settings' | 'nav.friends' | 'nav.profile' };

export function backFrom(path: string, signedIn: boolean): BackTo {
  if (!signedIn) return { path: '/login', label: 'auth.login' };
  // a board is looked at while creating a game: back to it, with that board chosen
  if (path.startsWith('/boards/')) return { path: `/games/new?board=${path.split('/')[2]}`, label: 'new.title' };
  if (path.startsWith('/games')) return { path: '/games', label: 'nav.games' };
  if (path.startsWith('/friends/')) return { path: '/friends', label: 'nav.friends' };
  if (path === '/profile/edit' || path === '/achievements') return { path: '/profile', label: 'nav.profile' };
  return { path: '/', label: 'nav.home' };
}
