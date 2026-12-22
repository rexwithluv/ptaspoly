export type Toast = {
  id: number; text: string; kind: 'info' | 'error' | 'good'; href?: string; ms: number;
  /** a notice that leads somewhere: the small line over the title, its icon and the button's word */
  label?: string; icon?: string; action?: string;
};
export const toasts = $state<Toast[]>([]);
let seq = 0;
const timers = new Map<number, ReturnType<typeof setTimeout>>();

function add(item: Omit<Toast, 'id'>): number {
  const id = ++seq;
  toasts.push({ id, ...item });
  timers.set(id, setTimeout(() => dismiss(id), item.ms));
  return id;
}

/** take a notice away (its X, a swipe, or opening what it points to) */
export function dismiss(id: number) {
  clearTimeout(timers.get(id));
  timers.delete(id);
  const i = toasts.findIndex((t) => t.id === id);
  if (i >= 0) toasts.splice(i, 1);
}

/** a short message at the bottom; with `href` it is a link */
export function toast(text: string, kind: Toast['kind'] = 'info', ms = 3800, href?: string) {
  return add({ text, kind, ms, href });
}

/**
 * A notice that leads somewhere («your turn in X», a friend request): a card in the theme's
 * colour with the place to go, an X and swipe to take it away. It goes by itself after `ms`, or
 * as soon as the page it points to is open.
 */
export function notice(o: { label: string; title: string; href: string; icon?: string; action?: string; ms?: number }) {
  return add({ text: o.title, kind: 'good', ms: o.ms ?? 8000, href: o.href, label: o.label, icon: o.icon ?? 'dice', action: o.action });
}

/** the path a notice points to, without its #part: opening it makes the notice pointless */
export const pathOf = (href: string) => href.split('#')[0].split('?')[0].replace(/\/$/, '');
