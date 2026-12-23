import { beforeEach, describe, expect, it, vi } from 'vitest';

/* Saving the preferences: one request at a time, and the last change always arrives. */
const w = vi.hoisted(() => {
  const g = globalThis as Record<string, unknown>;
  const node = { dataset: {}, setAttribute: () => {} };
  g.document = { documentElement: node, querySelector: () => null };
  g.getComputedStyle = () => ({ getPropertyValue: () => '' });
  g.localStorage = { getItem: () => null, setItem: () => {} };
  return { sent: [] as { theme: string; dark: string }[], answer: [] as (() => void)[] };
});
vi.mock('./api', () => ({
  api: (_path: string, opts: { body: { ui_prefs: { theme: string; dark: string } } }) => {
    const { theme, dark } = opts.body.ui_prefs;
    w.sent.push({ theme, dark });
    return new Promise<void>((done) => w.answer.push(done));
  }
}));

const { setUi } = await import('./theme.svelte');
const flush = () => new Promise((r) => setTimeout(r, 0));

beforeEach(() => {
  w.sent.length = 0;
  w.answer.length = 0;
});

describe('saving the preferences', () => {
  it('two changes in a row never travel at once, and the last save has both', async () => {
    const first = setUi({ theme: 'burbuja' });
    const second = setUi({ dark: 'light' });
    setUi({ dark: 'dark' });
    await flush();
    expect(w.sent).toHaveLength(1);
    w.answer[0]();
    await flush();
    expect(w.sent).toHaveLength(2); // the two changes made meanwhile, in one go
    expect(w.sent[1]).toEqual({ theme: 'burbuja', dark: 'dark' });
    w.answer[1]();
    await Promise.all([first, second]);
    setUi({ dark: 'auto' }); // and later ones are saved as always
    await flush();
    expect(w.sent).toHaveLength(3);
    w.answer[2]();
  });
});
