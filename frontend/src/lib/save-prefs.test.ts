import { beforeEach, describe, expect, it, vi } from 'vitest';

/* Saving the preferences: one request at a time, only what was touched, and the last change always
   arrives; and taking what another device saved without losing what is still on its way (#324). */
const w = vi.hoisted(() => {
  const g = globalThis as Record<string, unknown>;
  const node = { dataset: {}, setAttribute: () => {} };
  g.document = { documentElement: node, querySelector: () => null, addEventListener: () => {} };
  g.getComputedStyle = () => ({ getPropertyValue: () => '' });
  const kept = new Map<string, string>();
  g.localStorage = { getItem: (k: string) => kept.get(k) ?? null, setItem: (k: string, v: string) => void kept.set(k, v), removeItem: (k: string) => void kept.delete(k) };
  return { sent: [] as Record<string, unknown>[], answer: [] as { ok: () => void; fail: (e: Error) => void }[] };
});
vi.mock('./api', () => {
  class ApiError extends Error {
    constructor(public status: number, public code: string) { super(code); }
  }
  return {
    ApiError,
    api: (_path: string, opts: { body: { ui_prefs: Record<string, unknown> } }) => {
      w.sent.push(opts.body.ui_prefs);
      return new Promise<void>((ok, fail) => w.answer.push({ ok, fail }));
    }
  };
});

const { ApiError } = await import('./api');
const { adoptServerPrefs, setUi, ui } = await import('./theme.svelte');
const flush = () => new Promise((r) => setTimeout(r, 0));

beforeEach(() => {
  adoptServerPrefs(null);
  adoptServerPrefs({});
  w.sent.length = 0;
  w.answer.length = 0;
});

describe('saving the preferences', () => {
  it('two changes in a row never travel at once, and only what was touched is sent', async () => {
    const first = setUi({ theme: 'burbuja' });
    const second = setUi({ dark: 'light' });
    setUi({ dark: 'dark' });
    await flush();
    expect(w.sent).toEqual([{ theme: 'burbuja' }]);
    w.answer[0].ok();
    await flush();
    expect(w.sent[1]).toEqual({ dark: 'dark' }); // the two changes made meanwhile, in one go
    w.answer[1].ok();
    await Promise.all([first, second]);
    setUi({ dark: 'auto' }); // and later ones are saved as always
    await flush();
    expect(w.sent).toHaveLength(3);
    w.answer[2].ok();
    await flush();
  });

  it('what another device saved arrives, without undoing what is on its way', async () => {
    setUi({ sound: false });
    await flush();
    adoptServerPrefs({ theme: 'rua', sound: true }); // read before our change got there
    expect([ui.theme, ui.sound]).toEqual(['rua', false]);
    w.answer[0].ok();
    await flush();
    expect(w.sent).toEqual([{ sound: false }]);
    adoptServerPrefs({ theme: 'rua', sound: true }); // and changed back later, elsewhere
    expect(ui.sound).toBe(true);
  });

  it('without connection it waits for the next time the account is read', async () => {
    const save = setUi({ text: 'large' });
    await flush();
    w.answer[0].fail(new ApiError(0, 'network'));
    await save;
    adoptServerPrefs({ text: 'normal' });
    expect(ui.text).toBe('large');
    await flush();
    expect(w.sent[1]).toEqual({ text: 'large' });
    w.answer[1].ok();
    await flush();
  });

  it('if the server says no, it does not insist', async () => {
    const save = setUi({ text: 'xlarge' });
    await flush();
    w.answer[0].fail(new ApiError(422, 'invalid'));
    await save;
    adoptServerPrefs({ text: 'normal' });
    expect(ui.text).toBe('normal');
    expect(w.sent).toHaveLength(1);
  });

  it('the page is closed before the account has it: it goes the next time', async () => {
    setUi({ theme: 'burbuja' });
    await flush();
    vi.resetModules(); // the page loads again, and the request was lost with the old one
    const again = await import('./theme.svelte');
    again.adoptServerPrefs({ theme: 'rua' });
    expect(again.ui.theme).toBe('burbuja');
    await flush();
    expect(w.sent[1]).toEqual({ theme: 'burbuja' });
    w.answer[1].ok();
    await flush();
    vi.resetModules();
    const later = await import('./theme.svelte');
    later.adoptServerPrefs({ theme: 'rua' });
    expect(later.ui.theme).toBe('rua');
  });
});
