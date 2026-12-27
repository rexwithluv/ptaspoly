import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { Shuffle } from './jukebox';

type Box = { ctx: unknown; order: Shuffle | null; calls: string[]; stuck: (why: string) => void };
const boxes: Box[] = [];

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
  FADE_S: 1.5,
  DUCK_LEVEL: 0.35,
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

vi.mock('./jukebox', async (original) => ({
  ...(await original<typeof import('./jukebox')>()),
  Jukebox: class {
    calls: string[] = [];
    order: Shuffle | null = null;
    constructor(readonly ctx: unknown, readonly volume: number, _deps: unknown, readonly stuck: (why: string) => void) {
      boxes.push(this);
    }
    play(round: Shuffle | null) {
      this.calls.push(round ? 'play' : 'silence');
      if (round) this.order = round;
    }
    ready() { this.calls.push('ready'); }
    setVolume(v: number) { this.calls.push(`volume ${v}`); }
    duck() { this.calls.push('duck'); }
    fadeAll() { this.calls.push('fade'); return 0; }
    close() { this.calls.push('close'); }
  }
}));

const { hushMusic, setMenuMusic, setMusic } = await import('./music');
const flush = () => new Promise((r) => setTimeout(r, 0));

beforeEach(async () => {
  setMusic(null);
  setMenuMusic(null);
  await flush();
  w.hooks.drop.forEach((fn) => fn()); // each test starts on a fresh context
  w.engines.length = 0;
  boxes.length = 0;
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

describe('the tracks uploaded for the board', () => {
  const awake = () => { w.gestured = true; w.ctx.state = 'running'; };
  const start = async (songs = [7, 8]) => { awake(); setMusic('tui', 0.5, songs, true); await flush(); return boxes.at(-1)!; };

  it('each moment has its round, on the same player, and the game\'s goes on where it was', async () => {
    const box = await start();
    const game = box.order!;
    expect(box.calls).toEqual(['play']);
    expect(w.engines).toEqual([]); // the piece is not even made
    game.at = 40;
    setMusic('auction', 0.5, [9], true);
    await flush();
    expect(box.order!.current).toBe(9);
    setMusic('tui', 0.5, [7, 8], true);
    await flush();
    expect(boxes).toHaveLength(1);
    expect(box.order).toBe(game);
    expect(game.at).toBe(40);
  });

  it('a moment without any plays the game\'s own music, and then they are back', async () => {
    const box = await start();
    const game = box.order;
    setMusic('jail', 0.5, [], true);
    await flush();
    expect(box.calls.at(-1)).toBe('silence');
    expect(w.engines.at(-1)!.plays).toEqual(['jail']);
    setMusic('tui', 0.5, [7, 8], true);
    await flush();
    expect(w.engines.at(-1)!.plays).toEqual(['jail', null]);
    expect([box.order, box.calls.at(-1)]).toEqual([game, 'play']);
  });

  it('only another moment has them: the player is made ready on a tap', async () => {
    awake();
    setMusic('tui', 0.5, [], true);
    await flush();
    expect(w.engines.at(-1)!.plays).toEqual(['tui']);
    expect(boxes[0].calls).toEqual(['silence']);
    w.hooks.change.forEach((fn) => fn());
    expect(boxes[0].calls.at(-1)).toBe('ready'); // inside the tap itself
  });

  it('go when you leave, and the next game starts afresh', async () => {
    const box = await start();
    setMusic(null);
    await flush();
    expect(box.calls.slice(-2)).toEqual(['fade', 'close']);
    expect((await start()).order).not.toBe(box.order);
  });

  it('none of them plays: the piece of the board', async () => {
    const box = await start();
    box.order!.drop();
    box.order!.drop();
    box.stuck('broken');
    await flush();
    expect(w.engines.at(-1)!.plays).toEqual(['tui']);
    // another chance when the app comes back to the screen
    w.listeners.get('visibilitychange')?.();
    await flush();
    expect(box.order!.current).not.toBeNull();
    expect(w.engines.at(-1)!.plays).toEqual(['tui', null]);
  });

  it('the browser wants a tap: the piece until then, and the track inside the tap', async () => {
    const box = await start();
    box.stuck('tap');
    await flush();
    expect(w.engines.at(-1)!.plays).toEqual(['tui']);
    w.hooks.change.forEach((fn) => fn());
    await flush();
    expect(box.calls.at(-1)).toBe('play');
    expect(w.engines.at(-1)!.plays).toEqual(['tui', null]);
  });

  it('come back with the same song after hiding the app', async () => {
    const box = await start();
    const song = box.order!.current;
    w.doc.visibilityState = 'hidden';
    w.hooks.drop.forEach((fn) => fn());
    w.listeners.get('visibilitychange')?.();
    await flush();
    expect(box.calls.slice(-2)).toEqual(['fade', 'close']);
    w.doc.visibilityState = 'visible';
    w.listeners.get('visibilitychange')?.();
    await flush();
    expect(boxes).toHaveLength(2);
    expect(boxes[1].order).toBe(box.order);
    expect(boxes[1].order!.current).toBe(song);
  });

  it('listening to a track in the administration silences the rest meanwhile', async () => {
    awake();
    setMenuMusic('menu', 0.5);
    await flush();
    hushMusic(true);
    await flush();
    expect(w.engines.at(-1)!.plays.at(-1)).toBeNull();
    hushMusic(false);
    await flush();
    expect(w.engines.at(-1)!.plays.at(-1)).toBe('menu');
  });
});
