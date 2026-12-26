import { es, type Dict } from './es';
import { gl } from './gl';

export type Locale = 'es' | 'gl';
const dicts: Record<Locale, Dict> = { es, gl };
const STORAGE_KEY = 'ptaspoly.locale';

function initialLocale(): Locale {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === 'es' || saved === 'gl') return saved;
  } catch {
    /* storage may be unavailable */
  }
  const nav = typeof navigator !== 'undefined' ? navigator.language : 'es';
  return nav.toLowerCase().startsWith('gl') ? 'gl' : 'es';
}

export type Address = 'f' | 'm' | 'n';
/** how the person reading is addressed (#74): generic texts ("invite your friends") follow it.
 *  "n" (no gender) when nobody is signed in. Set by setMe in session.svelte.ts. */
export const i18n = $state({ locale: initialLocale() as Locale, address: 'n' as Address, voice: 'default' });

/** the board's voice (#109): texts with a «key@voice» variant use it (the USC says «revisión», not «Cruising»).
 *  The game page sets it for its board; describeEvent and narrate pass the voice of each game's board. */
export function setBoardVoice(voice: string | null | undefined) {
  i18n.voice = voice || 'default';
}

/** how a board talks: its voice and, if the game chose another jail (#294), the jail's: «usc+grandma» */
export function boardVoice(board: { voice?: string; jail?: string | null } | null | undefined): string {
  return [board?.voice || 'default', board?.jail].filter(Boolean).join('+');
}

export function setReaderAddress(address: Address | null | undefined) {
  i18n.address = address === 'f' || address === 'm' ? address : 'n';
}

export function setLocale(locale: Locale) {
  i18n.locale = locale;
  try {
    localStorage.setItem(STORAGE_KEY, locale);
  } catch {
    /* ignore */
  }
  document.documentElement.lang = locale;
}

export type Key = keyof Dict;

/** Translate a key. Reading i18n.locale makes templates re-render when the language changes. */
export function t(key: Key | string, params: Record<string, unknown> = {}): string {
  const dict = dicts[i18n.locale] as Record<string, unknown>;
  const base = dicts.es as Record<string, unknown>;
  const voice = (params.voice as string | undefined) ?? i18n.voice;
  // «usc+grandma»: the words of the jail chosen for the game (#294) come before the board's
  let value: unknown;
  for (const v of voice.split('+').reverse()) if (v !== 'default') value ??= dict[`${key}@${v}`] ?? base[`${key}@${v}`];
  value ??= dict[key] ?? base[key];
  // `me`: the reader's form of address, for texts that speak to or about people in general
  if (typeof value === 'function') return (value as (p: Record<string, unknown>) => string)({ me: i18n.address, ...params });
  if (typeof value === 'string') return value;
  return key;
}

/** Pick the right language from a {es, gl} object coming from the board YAML. */
export function loc(text: Record<string, string> | undefined | null): string {
  if (!text) return '';
  return text[i18n.locale] ?? text.es ?? Object.values(text)[0] ?? '';
}

export function errorMessage(code: string | undefined): string {
  if (!code) return t('err.generic');
  const key = `err.${code}`;
  const msg = t(key);
  return msg === key ? t('err.generic') : msg;
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '';
  const d = new Date(iso.endsWith('Z') ? iso : iso + 'Z');
  return d.toLocaleString(i18n.locale === 'gl' ? 'gl-ES' : 'es-ES', {
    weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit'
  });
}

/** A day and its month, for a date some days away: «lunes, 28 de diciembre». */
export function dayOf(iso: string): string {
  return new Date(iso.endsWith('Z') ? iso : iso + 'Z')
    .toLocaleDateString(i18n.locale === 'gl' ? 'gl-ES' : 'es-ES', { weekday: 'long', day: 'numeric', month: 'long' });
}

/** How long is left: «2 d 3 h», «1 h 5 min», «12 min», and in the last minute «42 s» (#164). */
export function formatDuration(ms: number, { seconds = true }: { seconds?: boolean } = {}): string {
  if (ms <= 0) return t('time.up');
  // lists refresh once a minute: there the last minute reads «< 1 min», never a stale «42 s»
  if (ms < 60_000) return seconds ? `${Math.ceil(ms / 1000)} s` : '< 1 min';
  const min = Math.floor(ms / 60000);
  const h = Math.floor(min / 60);
  const d = Math.floor(h / 24);
  if (d >= 1) return `${d} d ${h % 24} h`;
  if (h >= 1) return `${h} h ${min % 60} min`;
  return `${min} min`;
}

/** «Quedan 12 min», or «Se acabó el tiempo» once the deadline has passed (#164). */
export function timeLeft(ms: number): string {
  return ms <= 0 ? t('time.up') : t('games.time_left', { time: formatDuration(ms, { seconds: false }) });
}
