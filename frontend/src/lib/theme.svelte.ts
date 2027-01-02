import { api, ApiError } from './api';
import { coinMark, svgDoc } from './brand-mark';
import type { Idol } from './prayer';
import type { PropsView } from './propsview';
import { seasonOf, type Season } from './season';

export type Skin = 'tradicional' | 'casina' | 'burbuja' | 'rua';
export type UiPrefs = {
  theme: Skin;
  sound: boolean;
  /** background music, in the games and in the menus (off by default; it also needs `sound`) */
  music: boolean;
  /** its volume, 0 to 100 */
  music_volume: number;
  motion: 'full' | 'reduced';
  dark: 'auto' | 'light' | 'dark';
  /** animation pace; "step" waits for a tap after each move */
  speed: 'normal' | 'slow' | 'step';
  /** end the turn by itself after rolling when there is nothing left to decide */
  auto_end: boolean;
  /** the keys of the game (#446), drawn on their buttons; letters and numbers have to have a way to be turned off (WCAG 2.1.4) */
  shortcuts: boolean;
  /** narrator mode (#57): the board centre tells the big moments like a commentator */
  narrator: boolean;
  /** …and reads them aloud (browser speech synthesis) */
  narrator_voice: boolean;
  /** text size (#79) */
  text: 'normal' | 'large' | 'xlarge';
  /** high contrast (#79); also on when the device asks for more contrast */
  contrast: boolean;
  /** the +18 boards out of «Nueva partida» and «Buscar partida» (#23) */
  hide_adult: boolean;
  /** snow in Nadal, confetti in Entroido… by the date (season.ts) */
  festive: boolean;
  /** the chat: the newest message at the bottom (as always) or on top, with the box to write above */
  chat_order: 'old_first' | 'new_first';
  /** the box to write in the chat: a tray stuck to its foot, or a card like a Suerte card */
  chat_box: 'bar' | 'card';
  /** your properties in a game: the list, title deeds by group, cards with buttons, or a pile per group (#184) */
  props_view: PropsView;
  /** who you prayed to last at the BoyBerry: already chosen the next time */
  idol: Idol;
};

export const SKINS: Skin[] = ['tradicional', 'casina', 'burbuja', 'rua'];
/** a stored skin name, valid today (unknown ones fall back to the default, and so does Duro, retired in #215) */
export function knownSkin(name: unknown): Skin {
  if (typeof name !== 'string') return 'tradicional';
  if ((SKINS as string[]).includes(name)) return name as Skin;
  return 'tradicional';
}
const DEFAULTS: UiPrefs = { theme: 'tradicional', sound: true, music: false, music_volume: 45, motion: 'full', dark: 'auto', speed: 'normal', auto_end: false, shortcuts: true, narrator: false, narrator_voice: false, text: 'normal', contrast: false, hide_adult: false, festive: true, chat_order: 'old_first', chat_box: 'bar', props_view: 'list', idol: 'badgyal' };
const KEY = 'ptaspoly.ui';

function load(): UiPrefs {
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) {
      const saved = { ...DEFAULTS, ...JSON.parse(raw) };
      return { ...saved, theme: knownSkin(saved.theme) };
    }
  } catch {
    /* storage unavailable */
  }
  return { ...DEFAULTS };
}

export const ui = $state<UiPrefs>(load());

const media = typeof window !== 'undefined' ? window.matchMedia('(prefers-color-scheme: dark)') : null;
const moreContrast = typeof window !== 'undefined' ? window.matchMedia('(prefers-contrast: more)') : null;

/** High contrast actually used: the setting, or the device asking for it. */
export function highContrast(): boolean {
  return ui.contrast || !!moreContrast?.matches;
}

/** The colours a board gives to the whole page while one of its games is open (#251); null: your theme's. */
let boardLook: string | null = null;
export function wearBoardLook(look: string | null) {
  if (look === boardLook) return;
  boardLook = look;
  applyTheme();
}

/** Light or dark actually used. "auto" follows the device. */
export function resolvedMode(): 'light' | 'dark' {
  if (ui.dark === 'light' || ui.dark === 'dark') return ui.dark;
  return media?.matches ? 'dark' : 'light';
}

export function reducedMotion(): boolean {
  return ui.motion === 'reduced' || window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

let today = $state(new Date());
if (typeof document !== 'undefined') document.addEventListener('visibilitychange', () => { if (!document.hidden) today = new Date(); });
/** the holiday to dress up for now, if any and if it is wanted */
export const season = (): Season | null => (ui.festive ? seasonOf(today) : null);

export function applyTheme() {
  const root = document.documentElement;
  // a board changes only the colours (themes/boards.css), and it is always night there: the shapes and the letters are your theme's
  root.dataset.skin = ui.theme;
  root.dataset.mode = boardLook ? 'dark' : resolvedMode();
  if (boardLook) root.dataset.look = boardLook;
  else delete root.dataset.look;
  root.dataset.motion = ui.motion;
  root.dataset.text = ui.text;
  root.dataset.contrast = highContrast() ? 'more' : 'normal';
  // the favicon is the drawn coin in this theme's colours (#25)
  const css = getComputedStyle(root);
  const accent = css.getPropertyValue('--accent').trim();
  const ink = css.getPropertyValue('--accent-ink').trim();
  const icon = document.querySelector<HTMLLinkElement>('link[rel="icon"]');
  if (icon && accent && ink) icon.href = 'data:image/svg+xml,' + encodeURIComponent(svgDoc(coinMark(accent, ink)));
  const meta = document.querySelector('meta[name="theme-color"]');
  // the browser / status bar takes the colour of the header, not a band of another colour
  if (meta) meta.setAttribute('content', getComputedStyle(root).getPropertyValue('--bg').trim() || '#cdb98f');
}

media?.addEventListener('change', () => applyTheme());
moreContrast?.addEventListener('change', () => applyTheme());

/** what was changed here and the account does not have yet; kept on this device too, because the page
 *  can be closed or loaded again before the account gets it */
const UNSAVED = 'ptaspoly.ui.unsaved';
let unsaved: Partial<UiPrefs> = (() => {
  try { return JSON.parse(localStorage.getItem(UNSAVED) ?? '{}') as Partial<UiPrefs>; } catch { return {}; }
})();
function keepUnsaved() {
  try {
    if (Object.keys(unsaved).length) localStorage.setItem(UNSAVED, JSON.stringify(unsaved));
    else localStorage.removeItem(UNSAVED);
  } catch { /* storage unavailable: they last while the page is open */ }
}
let saving: Promise<boolean> | null = null;

/**
 * One save at a time, and only what was touched: the rest may have changed on another device (#324).
 * What changes meanwhile goes in the next one.
 */
function saveUi(): Promise<boolean> {
  saving ??= (async () => {
    let ok = true;
    while (Object.keys(unsaved).length) {
      const patch = { ...unsaved };
      try {
        await api('/me', { method: 'PATCH', body: { ui_prefs: patch } });
      } catch (e) {
        ok = false;
        // no connection (0), or the server is being restarted: they stay here and go with the next save,
        // or when the account is read again. If the server said no, there is no point in insisting
        if (!(e instanceof ApiError) || e.status === 0 || e.status >= 502) break;
      }
      for (const [k, v] of Object.entries(patch)) {
        if (unsaved[k as keyof UiPrefs] === v) delete unsaved[k as keyof UiPrefs];
      }
      keepUnsaved();
    }
    saving = null;
    return ok;
  })();
  return saving;
}

/** What is on the screen and on this device. */
function show(prefs: Partial<UiPrefs>) {
  Object.assign(ui, prefs);
  try {
    localStorage.setItem(KEY, JSON.stringify(ui));
  } catch {
    /* ignore */
  }
  applyTheme();
}

/** Update preferences locally (instant) and on the account. Says whether the account has them. */
export async function setUi(patch: Partial<UiPrefs>): Promise<boolean> {
  show(patch);
  Object.assign(unsaved, patch);
  keepUnsaved();
  return saveUi();
}

/** The account's preferences, every time it is read (setMe): on signing in, on coming back to the app
 *  and every minute, so what changes on one device reaches the others. What was changed here and is
 *  still on its way stays. */
export function adoptServerPrefs(prefs: Partial<UiPrefs> | null | undefined) {
  if (!prefs) {
    unsaved = {}; // signed out: nothing to carry over to the next account
    keepUnsaved();
    return;
  }
  const next: UiPrefs = { ...DEFAULTS, ...prefs, theme: knownSkin(prefs.theme), ...unsaved };
  if (Object.entries(next).some(([k, v]) => ui[k as keyof UiPrefs] !== v)) show(next);
  if (Object.keys(unsaved).length) saveUi();
}
