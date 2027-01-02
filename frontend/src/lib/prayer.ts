import { i18n, t } from './i18n/index.svelte';

export type Answer = 'good' | 'bad';

/** Who answers at the BoyBerry: each person chooses when they pray. Same odds with all of them (engine.IDOLS) */
export const IDOLS = ['badgyal', 'ariana', 'gaga'] as const;
export type Idol = (typeof IDOLS)[number];
const WHO: Record<Idol, { name: string; icon: string }> = {
  badgyal: { name: 'Bad Gyal', icon: 'badgyal' }, ariana: { name: 'Ariana Grande', icon: 'ariana' }, gaga: { name: 'Lady Gaga', icon: 'gaga' }
};
const isIdol = (x: unknown): x is Idol => (IDOLS as readonly unknown[]).includes(x);
export const idolName = (idol: Idol | null): string => (idol ? WHO[idol].name : '');

/** The idols of this board, or none: elsewhere it is God who listens */
export const idolsHere = (voice = i18n.voice): readonly Idol[] => (voice.split('+').includes('boyberry') ? IDOLS : []);
/** Who a prayer was to. One that does not say is from before choosing existed: to Lady Gaga */
export const idolOf = (said: string | null | undefined, voice = i18n.voice): Idol | null =>
  idolsHere(voice).length ? (isIdol(said) ? said : 'gaga') : null;
/** what is drawn: the idol, or the praying hands */
export const prayerIcon = (idol: Idol | null) => (idol ? WHO[idol].icon : 'pray');
/** the same for an event of the history; while nobody has been chosen (offered, declined), the hands */
export const prayerEventIcon = (kind: string, said: string | null | undefined, voice = i18n.voice) =>
  prayerIcon(['prayer_started', 'prayer_answered', 'prayer_unanswered'].includes(kind) ? idolOf(said, voice) : null);

/**
 * The two options of a situation, in an order that depends only on the situation: the good one is
 * not always first, and it does not jump around when the page draws again.
 */
export function optionOrder(question: string): [Answer, Answer] {
  let h = 0;
  for (const ch of question) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return h % 2 ? ['bad', 'good'] : ['good', 'bad'];
}

/** «a, b y c»: what someone did in each situation, as one phrase (second person when it is the reader).
 *  Here and below, `voice` is the board's (the game page already speaks with it) */
export function deeds(questions: string[], answers: (Answer | undefined)[], you: boolean, voice?: string): string {
  const parts = questions.map((q, i) => t(`pray.did.${q}.${answers[i] ?? 'good'}${you ? '.you' : ''}`, { voice }));
  if (parts.length < 2) return parts.join('');
  return `${parts.slice(0, -1).join(', ')} ${t('pray.and')} ${parts[parts.length - 1]}`;
}

/** what is left until God answers, as m:ss (or h:mm:ss); null once it is time */
export function timeLeft(until: string | null | undefined, now: number): string | null {
  if (!until) return null;
  const ms = Date.parse(until) - now;
  if (!Number.isFinite(ms) || ms <= 0) return null;
  const s = Math.ceil(ms / 1000);
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
  const pad = (n: number) => String(n).padStart(2, '0');
  return h ? `${h}:${pad(m)}:${pad(sec)}` : `${m}:${pad(sec)}`;
}

/** where the money turns up when God listens: the same story for everybody, every time it is told */
const FINDS = ['note', 'coat', 'sofa', 'gran', 'scratch', 'book', 'piggy', 'wash'] as const;
export function found(player: string, amount: number, you: boolean, voice?: string): string {
  return t(`pray.find.${pick(FINDS, player, amount)}${you ? '' : '.they'}`, { voice });
}

/** what God says when only two are left and there is no wait: always the same for the same prayer */
export const QUIPS = {
  heard: ['cats', 'adam', 'queue', 'company', 'final'],
  silent: ['winner', 'somebody', 'home', 'seen', 'popcorn']
} as const;
export function quip(player: string, amount: number, heard: boolean): string {
  const key = heard ? 'heard' : 'silent';
  return t(`pray.two.${key}.${pick(QUIPS[key], player, amount)}`);
}

/** what goes with the answer: an idol always says something; God, only with two left (`two`) */
export function saying(player: string, amount: number, heard: boolean, two: boolean, idol: Idol | null): string | null {
  if (!idol) return two ? quip(player, amount, heard) : null;
  if (two && idol === 'gaga') return quip(player, amount, heard); // hers are the board's own (…@boyberry)
  return t(`idol.${idol}.${two ? 'two_' : ''}${heard ? 'heard' : 'silent'}.${pick([1, 2, 3], player, amount)}`);
}

function pick<T>(list: readonly T[], player: string, amount: number): T {
  let h = amount;
  for (const ch of player) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return list[h % list.length];
}
