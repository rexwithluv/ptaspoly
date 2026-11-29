export type Toast = { id: number; text: string; kind: 'info' | 'error' | 'good'; href?: string };
export const toasts = $state<Toast[]>([]);
let seq = 0;

/** a short message at the bottom; with `href` it is a link (e.g. "your turn in «X»") */
export function toast(text: string, kind: Toast['kind'] = 'info', ms = 3800, href?: string) {
  const id = ++seq;
  toasts.push({ id, text, kind, href });
  setTimeout(() => {
    const i = toasts.findIndex((t) => t.id === id);
    if (i >= 0) toasts.splice(i, 1);
  }, ms);
}
