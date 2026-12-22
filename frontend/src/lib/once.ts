/**
 * Something several open tabs may notice at the same moment (the same game open twice), to be
 * said only once: the tab in front (with the focus) says it at once and leaves a mark; a tab
 * without the focus waits a moment and stays quiet if another one already said it.
 */
export interface OnceStore {
  get(key: string): string | null;
  set(key: string, value: string): void;
  keys(): string[];
  remove(key: string): void;
}

const PREFIX = 'ptaspoly.sound.';
/** a mark counts for a minute */
export const MARK_MS = 60_000;

export function onceAcrossTabs(
  key: string,
  say: () => void,
  { focused, store, now = Date.now, later = (fn: () => void, ms: number) => void setTimeout(fn, ms), random = Math.random }: {
    focused: boolean;
    store: OnceStore | null;
    now?: () => number;
    later?: (fn: () => void, ms: number) => void;
    random?: () => number;
  }
) {
  const mark = PREFIX + key;
  const said = () => {
    try {
      return !!store && now() - Number(store.get(mark) ?? 0) < MARK_MS;
    } catch {
      return false;
    }
  };
  const go = () => {
    try {
      if (store) {
        store.set(mark, String(now()));
        for (const k of store.keys()) if (k.startsWith(PREFIX) && now() - Number(store.get(k) ?? 0) > MARK_MS) store.remove(k);
      }
    } catch {
      /* storage unavailable: say it anyway */
    }
    say();
  };
  if (said()) return;
  if (focused) go();
  else later(() => { if (!said()) go(); }, 500 + random() * 500);
}

/** the browser's localStorage as a store, or null where it cannot be used */
export function localStore(): OnceStore | null {
  try {
    const ls = window.localStorage;
    return {
      get: (k) => ls.getItem(k),
      set: (k, v) => ls.setItem(k, v),
      keys: () => Array.from({ length: ls.length }, (_, i) => ls.key(i)).filter((k): k is string => k !== null),
      remove: (k) => ls.removeItem(k)
    };
  } catch {
    return null;
  }
}
