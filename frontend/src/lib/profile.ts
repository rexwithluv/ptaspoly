/*
 * Profiles (v3): the shapes of `/api/me/profile` and `/api/friends/{id}/profile`, and the small
 * texts both pages and the deed to share have in common.
 */
import type { Almost, Medal } from './achievements';
import { DARK, LIGHT, luminance } from './components/Piece.svelte';
import type { Person } from './friends.svelte';
import { i18n, loc, t } from './i18n/index.svelte';
import { groupThousands, ptas } from './money';

/** the same lists as COVERS and HIDEABLE in backend services/profiles.py: the covers for everybody */
export const COVERS = ['vila', 'ria', 'noite', 'campus'] as const;
/** and the ones that are won with an achievement (PRIZES in services/achievements.py) */
export const PRIZE_COVERS = ['farolas', 'arcoiris', 'fogueiras', 'mapamundi', 'catedral', 'boyberry', 'cortina'] as const;
export type Cover = (typeof COVERS)[number] | (typeof PRIZE_COVERS)[number];
export type Hideable = 'numbers' | 'games' | 'medals';

export type Stats = {
  games: { played: number; active: number; finished: number; won: number }; rent: { total: number; week: number };
  best_square: { name: Record<string, string>; amount: number } | null; top_rent: number; bankruptcies: number; on_time_streak: number;
};
/** `/api/me/numbers` and `/api/friends/{id}/numbers`: everything, by subject */
export type Numbers = {
  games: { played: number; active: number; finished: number; won: number; second: number; turns: number; on_time_streak: number; ruined: number; bankruptcies: number };
  money: { rent: number; top_rent: number; rent_paid: number; top_cash: number; salary: number; taxes: number };
  properties: { bought: number; at_once: number; houses: number; finished: number; mortgages: number; best_square: Stats['best_square'] };
  deals: { auctions: number; bargains: number; close_losses: number; trades: number };
  luck: { rolls: number; doubles: number; jailed: number; jail_doubles: number; cards: number; sums: number[] };
};
export type Recent = {
  id: string | null; name: string | null; board: Record<string, string> | null; finished_at: string | null; players: number;
  result: 'won' | 'played' | 'bankrupt' | 'left'; place: number | null;
};
export type Tally = { won: number; rent: number; auctions: number; ruined: number };
export type ProfilePerson = Person & { motto: string | null; cover: Cover; frame: string | null; title: string | null; house: boolean; since: string };
export type Profile = {
  person: ProfilePerson; mine: boolean; friendship_id: number | null; hidden: Hideable[];
  numbers: Stats | null; recent: Recent[] | null;
  medals: { count: number; total: number; showcase: Medal[]; all: Medal[] } | null; almost: Almost[] | null;
  versus: { games: number; finished: number; you: Tally; them: Tally } | null;
};

const contrast = (a: number, b: number) => (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);

/** someone's colour, darkened as much as light text on it needs (4.5:1), whatever the colour */
export function coverColor(hex: string): string {
  const rgb = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const from = rgb(/^#[0-9a-f]{6}$/i.test(hex) ? hex : '#5b7a3a');
  const to = rgb(DARK);
  for (let k = 0.15; ; k += 0.05) {
    const mixed = '#' + from.map((v, i) => Math.round(v + (to[i] - v) * Math.min(k, 1)).toString(16).padStart(2, '0')).join('');
    if (k >= 1 || contrast(luminance(LIGHT), luminance(mixed)) >= 4.5) return mixed;
  }
}

const lang = () => (i18n.locale === 'gl' ? 'gl-ES' : 'es-ES');

/** «juega desde noviembre», with the year when it was another one */
export function sinceText(day: string, now = new Date()): string {
  const d = new Date(`${day}T12:00:00`);
  const other = d.getFullYear() !== now.getFullYear();
  return t('profile.since', { when: new Intl.DateTimeFormat(lang(), { month: 'long', ...(other ? { year: 'numeric' } : {}) }).format(d) });
}

/** «hoy», «ayer», «18 dic» or «18 dic 2025»; the server's times are UTC without saying so */
export function dayText(at: string, now = new Date()): string {
  const d = new Date(/[zZ]|[+-]\d\d:\d\d$/.test(at) ? at : `${at}Z`);
  const midnight = (x: Date) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  const days = Math.round((midnight(now) - midnight(d)) / 86_400_000);
  if (days <= 0) return t('profile.today');
  if (days === 1) return t('profile.yesterday');
  const other = d.getFullYear() !== now.getFullYear();
  return new Intl.DateTimeFormat(lang(), { day: 'numeric', month: 'short', ...(other ? { year: 'numeric' } : {}) }).format(d);
}

/** how a game went, said to whoever played it («Ganaste») or about them («Ganó») */
export function resultText(r: Recent, who: { mine: boolean; address: 'f' | 'm' | 'n' }): string {
  if (r.result === 'played') return t('profile.result.played', { place: r.place, of: r.players, g: who.address });
  if (r.result === 'bankrupt') return t('profile.result.bankrupt', { of: r.players });
  return t(`profile.result.${r.result}${who.mine ? '.you' : ''}`, { of: r.players });
}

/** the lines of the deed */
export function deedRows(s: Stats): { label: string; value: string }[] {
  return [
    { label: t('my_deed.played'), value: groupThousands(s.games.played) },
    { label: t('my_deed.won'), value: groupThousands(s.games.won) },
    ...(s.top_rent ? [{ label: t('my_deed.top_rent'), value: ptas(s.top_rent) }] : []),
    ...(s.best_square ? [{ label: t('my_deed.street'), value: loc(s.best_square.name) }] : []),
    { label: t('my_deed.bankruptcies'), value: groupThousands(s.bankruptcies) }
  ];
}
