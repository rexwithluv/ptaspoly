/*
 * Where somebody was going when they had to sign in, create their account or get a new password (v3):
 * `?next=` travels with them through all of it. Only addresses of this app are followed.
 */
const DOORS = /^\/(hello|login|register|join|forgot|reset|verify|welcome)(\/|$)/;

/** The address to go to, with its `base`; null when there is none or it is not ours. */
export function nextOf(url: URL, base: string): string | null {
  const raw = url.searchParams.get('next');
  if (!raw?.startsWith('/')) return null;
  let to: URL;
  try { to = new URL(raw, url.origin); } catch { return null; }
  // «//otra.web» and «/\otra.web» are addresses of another site for a browser
  if (to.origin !== url.origin || to.pathname.startsWith('//') || !to.pathname.startsWith(`${base}/`)) return null;
  const path = to.pathname.slice(base.length);
  return path === '/' || DOORS.test(path) ? null : to.pathname + to.search;
}

/** A door that remembers where they were going. */
export const withNext = (door: string, next: string | null) => (next ? `${door}?next=${encodeURIComponent(next)}` : door);

/** What waits at the other side, to say it: a game (or its room), or a friend's link. */
export function placeOf(next: string | null, base: string): 'game' | 'friend' | null {
  const path = next?.slice(base.length) ?? '';
  if (/^\/games\/(?!(new|public)\b)[^/?]+/.test(path) || path.startsWith('/invite/')) return 'game';
  return /^\/friends\?(.*&)?code=/.test(path) ? 'friend' : null;
}
