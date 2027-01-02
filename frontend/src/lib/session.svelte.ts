import { api, ApiError } from './api';
import { adoptServerPrefs } from './theme.svelte';
import { setLocale, setReaderAddress, type Locale } from './i18n/index.svelte';

export type Me = {
  id: number;
  email: string;
  email_verified: boolean;
  /** the day the days to confirm the address end, while it is pending, and whether they are over (v3) */
  verify_by: string | null;
  must_verify: boolean;
  display_name: string;
  piece: string;
  avatar_color: string;
  locale: Locale;
  is_admin: boolean;
  legal_pending: string[];
  /** released versions with news this player has not seen yet, newest first (issue #62) */
  news: string[];
  /** friend requests received and not answered yet (#26), the number next to «Amigos» */
  friend_requests: number;
  /** achievements waiting to be claimed (v3) */
  to_claim: number;
  /** answers in the mailbox not read yet */
  feedback_replies: number;
  /** only for the administration: requests, reports and mailbox messages nobody has dealt with yet */
  admin_waiting?: number;
  push_available: boolean;
  email_available: boolean;
  ui_prefs: import('./theme.svelte').UiPrefs;
  timezone: string;
  quiet_start: number | null;
  quiet_end: number | null;
  away_until: string | null;
  address: 'f' | 'm' | 'n';
  pronouns: string | null;
  /** your profile (v3): a phrase, the drawing on top, and the parts your friends do not see */
  motto: string | null;
  cover: import('./profile').Cover;
  profile_hidden: import('./profile').Hideable[];
  /** prizes worn on the profile, and the achievements chosen for the showcase */
  frame: string | null;
  title: string | null;
  /** «De la casa»: marked by the administration, and whether your friends see it */
  house: boolean;
  house_shown: boolean;
  username: string | null;
  /** a free @nick made from the display name, until the player picks one */
  username_suggestion: string | null;
  /** two-step verification (#129): on for this account, offered by this server, and missing for an admin */
  two_factor: boolean;
  two_factor_available: boolean;
  two_factor_required: boolean;
};

export const session = $state<{ me: Me | null; loaded: boolean }>({ me: null, loaded: false });

/** Leaving on purpose (signing out, deleting the account): where to, and not «sign in to go on where you were». */
export const leaving: { to: string | null } = { to: null };
export function leave(to: string) {
  leaving.to = to;
  setMe(null);
}

export function setMe(me: Me | null) {
  session.me = me;
  session.loaded = true;
  if (me) setLocale(me.locale);
  setReaderAddress(me?.address);
  adoptServerPrefs(me?.ui_prefs);
}

export async function loadMe(): Promise<Me | null> {
  try {
    setMe(await api<Me>('/me'));
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) setMe(null);
    else throw e;
  }
  return session.me;
}
