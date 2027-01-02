/*
 * Where «Volver» goes from each screen (#299): always the same place, also when you came from a
 * notice or a link. The browser's own back button keeps doing its thing. Home, the sections of the
 * bar at the top (Partidas, Amigas) and a game's own header need none.
 */
export type BackTo = { path: string; label: 'nav.home' | 'nav.games' | 'auth.login' | 'new.title' | 'nav.settings' | 'nav.friends' | 'nav.profile' | 'nav.their_profile' };

export function backFrom(path: string, signedIn: boolean): BackTo {
  // without a session, `/` is the front page (or the sign-in page, in the installed app)
  if (!signedIn) return path === '/forgot' || path === '/reset' ? { path: '/login', label: 'auth.login' } : { path: '/', label: 'nav.home' };
  // a board is looked at while creating a game: back to it, with that board chosen
  if (path.startsWith('/boards/')) return { path: `/games/new?board=${path.split('/')[2]}`, label: 'new.title' };
  if (path.startsWith('/games')) return { path: '/games', label: 'nav.games' };
  const friend = path.match(/^\/friends\/([^/]+)\/numbers$/);
  if (friend) return { path: `/friends/${friend[1]}`, label: 'nav.their_profile' };
  if (path.startsWith('/friends/')) return { path: '/friends', label: 'nav.friends' };
  if (path === '/profile/edit' || path === '/profile/numbers' || path === '/achievements') return { path: '/profile', label: 'nav.profile' };
  return { path: '/', label: 'nav.home' };
}

/** Where the administration goes back to from a game it was looking at: the list it came from.
 *  The address of the game says which one (`?admin=finished`, `?admin=reports`). */
export function adminBack(from: string | null): string {
  if (from === 'reports') return '/admin?tab=reports';
  return `/admin?tab=games${from && /^[a-z]+$/.test(from) ? `&filter=${from}` : ''}`;
}
