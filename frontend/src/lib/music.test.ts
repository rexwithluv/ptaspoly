import { beforeEach, describe, expect, it, vi } from 'vitest';

/*
 * The controller (music.ts) with the shared context (sound.ts) and the engine replaced by fakes:
 * it waits for a tap, follows the page's visibility, fades out when the context is dropped, and a
 * clear-then-set in the same moment does not restart the piece.
 */
const w = vi.hoisted(() => {
  const listeners = new Map<string, () => void>();
  const doc = { visibilityState: 'visible', addEventListener: (k: string, fn: () => void) => listeners.set(k, fn) };
  (globalThis as Record<string, unknown>).document = doc;
  (globalThis as Record<string, unknown>).window = globalThis;
  const ctxListeners: (() => void)[] = [];
  const ctx = {
    state: 'suspended' as string,
    addEventListener: (_k: string, fn: () => void) => ctxListeners.push(fn),
    resume: () => Promise.resolve()
  };
  return {
    doc, listeners, ctx, ctxListeners,
    gestured: false,
    hooks: { change: [] as (() => void)[], drop: [] as (() => number)[], effect: [] as ((s: number) => void)[] },
    engines: [] as { ctx: unknown; plays: (string | null)[]; volumes: number[]; ducks: number[]; closed: boolean; fadeAll: () => number }[]
  };
});

vi.mock('./sound', () => ({
  musicContext: () => (w.gestured ? w.ctx : null),
  onAudioChange: (fn: () => void) => w.hooks.change.push(fn),
  onAudioDrop: (fn: () => number) => w.hooks.drop.push(fn),
  onEffect: (fn: (s: number) => void) => w.hooks.effect.push(fn)
}));
vi.mock('./music-engine', () => ({
  MusicEngine: class {
    plays: (string | null)[] = [];
    volumes: number[] = [];
    ducks: number[] = [];
    closed = false;
    constructor(readonly ctx: unknown, volume: number) {
      this.volumes.push(volume);
      w.engines.push(this);
    }
    play(id: string | null) { this.plays.push(id); }
    setVolume(v: number) { this.volumes.push(v); }
    duck(s: number) { this.ducks.push(s); }
    fadeAll() { return this.plays.at(-1) ? 1500 : 0; }
    close() { this.closed = true; }
  }
}));

const { setMenuMusic, setMusic } = await import('./music');
const flush = () => new Promise((r) => setTimeout(r, 0));

beforeEach(async () => {
  setMusic(null);
  setMenuMusic(null);
  await flush();
  w.hooks.drop.forEach((fn) => fn()); // each test starts on a fresh context
  w.engines.length = 0;
  w.gestured = false;
  w.ctx.state = 'suspended';
  w.doc.visibilityState = 'visible';
});

describe('the music on the game screen', () => {
  it('waits for the first tap, then starts as soon as the audio wakes', async () => {
    setMusic('tui', 0.4);
    await flush();
    expect(w.engines).toEqual([]); // no tap yet: nothing is made
    w.gestured = true; // the tap: sound.ts makes the context and wakes it
    w.hooks.change.forEach((fn) => fn());
    await flush();
    expect(w.engines).toEqual([]); // still waking up
    w.ctx.state = 'running';
    w.ctxListeners.forEach((fn) => fn());
    await flush();
    expect(w.engines).toHaveLength(1);
    expect(w.engines[0].plays).toEqual(['tui']);
    expect(w.engines[0].volumes).toEqual([0.4]);
  });

  it('a clear and a set in the same moment count as the set', async () => {
    w.gestured = true;
    w.ctx.state = 'running';
    setMusic('usc', 0.5);
    await flush();
    const e = w.engines.at(-1)!;
    setMusic(null);
    setMusic('usc', 0.5);
    await flush();
    expect(e.plays.filter((p) => p === null)).toEqual([]);
  });

  it('hides with the page and comes back with it', async () => {
    w.gestured = true;
    w.ctx.state = 'running';
    setMusic('jail', 0.5);
    await flush();
    const e = w.engines.at(-1)!;
    // sound.ts drops the context when the page hides: the music fades out on it, then closes
    w.doc.visibilityState = 'hidden';
    expect(w.hooks.drop.map((fn) => fn())).toEqual([1500]);
    w.listeners.get('visibilitychange')?.();
    await flush();
    await new Promise((r) => setTimeout(r, 1700));
    expect(e.closed).toBe(true);
    // back on screen: a new engine on the (new) context plays it again
    w.doc.visibilityState = 'visible';
    w.listeners.get('visibilitychange')?.();
    await flush();
    expect(w.engines.at(-1)).not.toBe(e);
    expect(w.engines.at(-1)!.plays).toEqual(['jail']);
  });

  it('leaving the game fades it out; sound effects make it step back', async () => {
    w.gestured = true;
    w.ctx.state = 'running';
    setMusic('auction', 0.5);
    await flush();
    const e = w.engines.at(-1)!;
    w.hooks.effect.forEach((fn) => fn(0.75));
    expect(e.ducks).toEqual([0.75]);
    setMusic(null);
    await flush();
    expect(e.plays.at(-1)).toBeNull();
  });
});

describe('the music of the menus', () => {
  const awake = () => { w.gestured = true; w.ctx.state = 'running'; };

  it('plays while there is no game, gives way to the game and comes back after it', async () => {
    awake();
    setMenuMusic('menu', 0.4);
    await flush();
    setMusic('tui', 0.4);
    await flush();
    setMusic(null);
    await flush();
    expect(w.engines).toHaveLength(1); // the same engine all along: crossfades, no restarts
    expect(w.engines[0].plays).toEqual(['menu', 'tui', 'menu']);
  });

  it('a lobby (the game asks for nothing) keeps it, and switching it off fades it out', async () => {
    awake();
    setMenuMusic('menu', 0.4);
    setMusic(null);
    await flush();
    expect(w.engines[0].plays.at(-1)).toBe('menu');
    setMenuMusic(null);
    await flush();
    expect(w.engines[0].plays.at(-1)).toBeNull();
  });

  it('follows the volume and stops with the app hidden', async () => {
    awake();
    setMenuMusic('menu', 0.4);
    await flush();
    setMenuMusic('menu', 0.2);
    await flush();
    expect(w.engines[0].volumes.at(-1)).toBe(0.2);
    w.doc.visibilityState = 'hidden';
    w.listeners.get('visibilitychange')?.();
    await flush();
    expect(w.engines[0].plays.at(-1)).toBeNull();
  });
});
