/*
 * Friends (#26): the shapes of `/api/friends` and a watcher that keeps the number of requests
 * waiting fresh (the badge next to «Amigos») and says so when a new one arrives.
 */
import { base } from '$app/paths';
import { api } from './api';
import { t } from './i18n/index.svelte';
import { localStore, onceAcrossTabs } from './once';
import { session, setMe, type Me } from './session.svelte';
import { notice } from './toast.svelte';

/** someone as a friend (or someone you look up) sees them: never the e-mail */
export type Person = {
  id: number; name: string; username: string | null; address: 'f' | 'm' | 'n'; pronouns: string | null; piece: string; color: string;
};
export type FriendRow = Person & { friendship_id: number; since: string };
export type Relation = 'none' | 'friend' | 'sent' | 'received' | 'blocked' | 'yourself';
export type Overview = {
  code: string;
  friends: FriendRow[];
  received: FriendRow[];
  sent: FriendRow[];
  blocked: (Person & { block_id: number })[];
  suggestions: (Person & { games_together: number })[];
  limits: { friends: number; pending_sent: number };
};

/** what the box «@nick o código» holds: a code (8 letters and digits, spaces allowed) or a @nick */
export function parseWho(text: string): { code?: string; nick?: string } | null {
  const raw = text.trim();
  if (!raw) return null;
  if (raw.startsWith('@')) return raw.length > 1 ? { nick: raw.slice(1) } : null;
  const code = raw.replace(/[\s-]/g, '').toUpperCase();
  if (/^[A-Z0-9]{8}$/.test(code)) return { code, nick: raw };
  return { nick: raw };
}

/** the link that opens Amigos with your code already looked up */
export const codeLink = (origin: string, code: string) => `${origin}${base}/friends?code=${encodeURIComponent(code)}#anadir`;

const CHECK_MS = 60_000;

/** from the layout, while signed in: refresh /me now and then, and on coming back to the app: the
 *  settings changed on another device (#324), and a new friend request, said once (one tab) */
export function watchFriends(): () => void {
  let stopped = false;
  let last = 0;
  const check = async (gap = CHECK_MS / 2) => {
    if (stopped || document.visibilityState !== 'visible' || Date.now() - last < gap) return;
    last = Date.now();
    const before = session.me?.friend_requests ?? 0;
    const me = await api<Me>('/me').catch(() => null);
    if (!me || stopped || !session.me) return;
    setMe(me);
    if (me.friend_requests <= before || location.pathname.startsWith(`${base}/friends`)) return;
    const data = await api<Overview>('/friends').catch(() => null);
    const newest = data?.received.at(-1);
    if (!newest) return;
    onceAcrossTabs(`friend:${newest.friendship_id}`, () =>
      notice({ label: t('friends.request_label'), title: newest.name, href: `${base}/friends#solicitudes`, icon: 'people', action: t('friends.request_see') }),
      { focused: document.hasFocus(), store: localStore() });
  };
  const every = setInterval(() => check(), CHECK_MS);
  const onVisible = () => check(3000);
  document.addEventListener('visibilitychange', onVisible);
  return () => {
    stopped = true;
    clearInterval(every);
    document.removeEventListener('visibilitychange', onVisible);
  };
}
