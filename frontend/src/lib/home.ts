/*
 * The home screen (v3): the shapes of `/api/me/plaza`, the headlines of "O Xornal" and what the
 * people in the square say. Nobody writes any of it: it all comes from what happened in the games.
 */
import { nameOf, type Almost } from './achievements';
import { loc, t } from './i18n/index.svelte';
import { dayText } from './profile';

export type Reaction = 'viva' | 'jaja' | 'pesame';
/** with the icon each one shows; the same list as REACTIONS in backend services/home.py */
export const REACTIONS: { kind: Reaction; icon: string }[] = [{ kind: 'viva', icon: 'trophy' }, { kind: 'jaja', icon: 'client-fair' }, { kind: 'pesame', icon: 'pray' }];
export type Reactions = Record<Reaction, number> & { mine: Reaction | null };

export type Who = { id: number | null; me: boolean; name: string; address: 'f' | 'm' | 'n'; piece: string; color: string };
export type NewsItem = {
  id: string; kind: string; who: Who | null; other: Who | null; game: { id: string; name: string } | null; voice: string;
  square: Record<string, string> | null; count: number; amount: number; at: string; reactions: Reactions;
  /** of an achievement (its level is `count`); without its name when it is a secret one you do not have */
  achievement?: { key: string | null; secret: boolean; detail: Record<string, unknown> | null };
};
type Table = { id: string; name: string };
export type PlazaPerson = {
  id: number; name: string; address: 'f' | 'm' | 'n'; piece: string; color: string;
  /** only a friend has a page to open; the rest lead to the game you share */
  friend: boolean; waits: Table | null; shared: Table | null; says: string | null;
};
export type Home = { started: boolean; plaza: { people: PlazaPerson[]; more: number }; news: NewsItem[]; almost: Almost[] };

/** «Bea levanta una iglesia en la Rúa do Príncipe», or «Levantas…» when it is yours */
export function headline(n: NewsItem): string {
  if (n.achievement) {
    const { key } = n.achievement;
    const level = n.count > 1 ? t('ach.level_short', { n: n.count }) : '';
    return t(`home.news.${key ? 'achievement' : 'secret'}${n.who?.me ? '.you' : ''}`, { who: n.who?.name ?? '', name: key ? nameOf(key) : '', level });
  }
  const p = { who: n.who?.name ?? '', other: n.other?.name ?? null, sq: loc(n.square), game: n.game?.name ?? null, n: n.count, amount: n.amount, voice: n.voice };
  const kind = n.kind === 'group_built' && n.count < 2 ? 'built' : n.kind;
  return t(`home.news.${kind}${n.who?.me ? '.you' : n.other?.me ? '.to_you' : ''}`, p);
}

/** the page behind a piece of news: the game, or whose achievement it is */
export const newsPath = (n: NewsItem) => (n.game ? `/games/${n.game.id}` : n.achievement ? (n.who?.me ? '/achievements' : n.who?.id ? `/friends/${n.who.id}` : null) : null);

/** where it happened, or what they did to get it; nothing when there is nothing to add */
export function newsPlace(n: NewsItem): string {
  if (!n.achievement) return n.game?.name ?? t('home.news.elsewhere');
  const time = n.achievement.key === 'night_owl' && n.achievement.detail?.time;
  return time ? (n.who?.me ? t('ach.night_owl.did', { time }).replace(/\.$/, '') : t('home.news.did.night_owl', { time })) : '';
}

/** «hace 20 min», «hace 3 h», «ayer»: the server's times are UTC without saying so */
export function agoText(at: string, now: number): string {
  const min = Math.floor((now - new Date(/[zZ]|[+-]\d\d:\d\d$/.test(at) ? at : `${at}Z`).getTime()) / 60_000);
  if (min < 24 * 60) return t('home.ago', { min: Math.max(0, min) });
  const day = dayText(at, new Date(now));
  return day === t('profile.today') ? t('profile.yesterday') : day;
}

export const newsIcon = (n: NewsItem) => ({ game_finished: 'trophy', bankrupt: 'broke' } as Record<string, string>)[n.kind];
export const isBuilding = (n: NewsItem) => n.kind === 'built' || n.kind === 'group_built';

/** how many ways there are of saying each thing (`home.say.<what>.<n>`) */
export const SAYS: Record<string, number> = {
  waits: 3, game_finished: 2, bankrupt: 2, built: 2, group_built: 2, paid: 2, resigned: 1, auction_won: 2, trade_executed: 2, achievement: 2, night: 1
};

const hash = (text: string) => { let h = 0; for (const c of text) h = (h * 31 + c.charCodeAt(0)) >>> 0; return h; };
const dayOf = (d: Date) => `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;

export type Placed = PlazaPerson & { x: number; y: number; size: number; line: string; walks: boolean };

// where each one stands, in % of the square: whoever has something to say takes the big places
const PLACES: Record<number, [number, number, number][]> = {
  1: [[50, 70, 54]],
  2: [[27, 66, 52], [73, 66, 52]],
  3: [[19, 65, 50], [81, 63, 48], [50, 74, 52]],
  4: [[17, 64, 50], [82, 62, 46], [54, 72, 52], [35, 81, 38]],
  5: [[17, 64, 50], [82, 62, 46], [53, 72, 52], [36, 81, 38], [69, 81, 38]]
};
const VOICES = 3;

/** Everyone in their place, with their line. The same all day long, so it does not jump at every visit. */
export function place(people: PlazaPerson[], now: Date, night: boolean): Placed[] {
  const said: Record<string, number> = {}; // two who say the same thing say it in other words
  const say = (what: string, id: number) => {
    said[what] ??= hash(`${dayOf(now)}-${id}`);
    return t(`home.say.${what}.${said[what]++ % SAYS[what]}`);
  };
  let left = VOICES;
  const asked = new Set<string>(); // one voice for each game that waits for you: the others tell their own news
  const spoken = people.map((p) => {
    const asks = p.waits && !asked.has(p.waits.id);
    if (p.waits) asked.add(p.waits.id);
    const what = asks ? 'waits' : p.says && p.says in SAYS ? p.says : null;
    return { ...p, line: what && left-- > 0 ? say(what, p.id) : '' };
  });
  // a quiet night: someone at a table of yours is up for more
  const awake = night && spoken.every((p) => !p.line) ? spoken.find((p) => p.shared) : null;
  if (awake) awake.line = say('night', awake.id);
  const places = PLACES[Math.min(spoken.length, 5)] ?? [];
  return [...spoken.filter((p) => p.line), ...spoken.filter((p) => !p.line)].slice(0, 5)
    .map((p, i) => ({ ...p, x: places[i][0], y: places[i][1], size: places[i][2], walks: i === 3 && !p.line }));
}

/** some days it drizzles, the same day for everyone; it says nothing about where you are */
export const drizzles = (now: Date) => hash(`orballo-${dayOf(now)}`) % 6 === 0;
