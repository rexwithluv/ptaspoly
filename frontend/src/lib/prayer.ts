import { i18n, t } from './i18n/index.svelte';

export type Answer = 'good' | 'bad';

/** who answers on this board: praying hands, or Lady Gaga at the BoyBerry */
export const prayerIcon = () => (i18n.voice.split('+').includes('boyberry') ? 'gaga' : 'pray');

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

function pick<T>(list: readonly T[], player: string, amount: number): T {
  let h = amount;
  for (const ch of player) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return list[h % list.length];
}
