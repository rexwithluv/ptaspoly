import { api } from './api';
import { coinMark, svgDoc } from './brand-mark';
import type { PropsView } from './propsview';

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
  /** narrator mode (#57): the board centre tells the big moments like a commentator */
  narrator: boolean;
  /** …and reads them aloud (browser speech synthesis) */
  narrator_voice: boolean;
  /** text size (#79) */
  text: 'normal' | 'large' | 'xlarge';
  /** high contrast (#79); also on when the device asks for more contrast */
  contrast: boolean;
  /** the chat: the newest message at the bottom (as always) or on top, with the box to write above */
  chat_order: 'old_first' | 'new_first';
  /** the box to write in the chat: a tray stuck to its foot, or a card like a Suerte card */
  chat_box: 'bar' | 'card';
  /** your properties in a game: the list, title deeds by group, cards with buttons, or a pile per group (#184) */
  props_view: PropsView;
};

export const SKINS: Skin[] = ['tradicional', 'casina', 'burbuja', 'rua'];
/** a stored skin name, valid today (unknown ones fall back to the default, and so does Duro, retired in #215) */
export function knownSkin(name: unknown): Skin {
  if (typeof name !== 'string') return 'tradicional';
  if ((SKINS as string[]).includes(name)) return name as Skin;
  return 'tradicional';
}
const DEFAULTS: UiPrefs = { theme: 'tradicional', sound: true, music: false, music_volume: 45, motion: 'full', dark: 'auto', speed: 'normal', auto_end: false, narrator: false, narrator_voice: false, text: 'normal', contrast: false, chat_order: 'old_first', chat_box: 'bar', props_view: 'list' };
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

/** Light or dark actually used. "auto" follows the device. */
export function resolvedMode(): 'light' | 'dark' {
  if (ui.dark === 'light' || ui.dark === 'dark') return ui.dark;
  return media?.matches ? 'dark' : 'light';
}

export function reducedMotion(): boolean {
  return ui.motion === 'reduced' || window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

export function applyTheme() {
  const root = document.documentElement;
  root.dataset.skin = ui.theme;
  root.dataset.mode = resolvedMode();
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

/**
 * One save at a time: every one sends all the preferences, so two on their way at once could arrive
 * the other way round and undo the last change. What changes meanwhile goes in the next one.
 */
let saving: Promise<void> | null = null;
let pending = false;
function saveUi(): Promise<void> {
  pending = true;
  saving ??= (async () => {
    while (pending) {
      pending = false;
      await api('/me', { method: 'PATCH', body: { ui_prefs: { ...ui } } }).catch(() => {});
    }
    saving = null;
  })();
  return saving;
}

/** Update preferences locally (instant) and, when signed in, on the account. */
export async function setUi(patch: Partial<UiPrefs>, save = true) {
  Object.assign(ui, patch);
  try {
    localStorage.setItem(KEY, JSON.stringify(ui));
  } catch {
    /* ignore */
  }
  applyTheme();
  if (save) await saveUi();
}

/** Server preferences win when they exist (another device may have changed them). */
export function adoptServerPrefs(prefs: Partial<UiPrefs> | null | undefined) {
  if (prefs) setUi({ ...DEFAULTS, ...prefs, theme: knownSkin(prefs.theme) }, false);
}
